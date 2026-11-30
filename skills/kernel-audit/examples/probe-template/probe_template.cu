// GPU differential probe template.  One case per process: `probe <op> <args...>` prints exactly one CSV row
//   r00,<op>,<inputs...>,<measurements...>,<cuda status>,<verdict>
// on stdout (diagnostics go to stderr), so a runner can collect one row per case and notice crashes (no row).
//
// The method, shown on a toy kernel copied from a real defect pattern (MAGMA magmablas_zswap, FM4HPC FINDINGS M309):
//   * the reference is written from the DOCUMENTED contract (BLAS: a negative increment starts the vector at
//     (n-1)|inc|), never from the code under test;
//   * buffers get guard zones before and after the documented extent, filled with a sentinel (or NaN for inputs),
//     and every guard write is counted: an out-of-bounds write shows up even when the result looks right;
//   * workspace is allocated at exactly the documented size, followed by a guard (a generous allocation hides overruns);
//   * after the call: synchronize, then cudaGetLastError, so a failed launch is reported instead of silently skipped.
// Build: nvcc -O2 -o probe probe_template.cu   (Windows: run vcvars64.bat first)      Run: probe swap 50 -1 1
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <string>
#include <vector>
#include <algorithm>
#include <cuda_runtime.h>

// ---- code under test (toy copy of the pattern: indexes from the base pointer for negative increments) ----------
__global__ void swap_kernel(int n, double* x, int incx, double* y, int incy) {
  int i = threadIdx.x + blockDim.x * blockIdx.x;
  if (i < n) { double* px = x + i * incx; double* py = y + i * incy; double t = *px; *px = *py; *py = t; }
}
static void lib_swap(int n, double* dx, int incx, double* dy, int incy) {
  swap_kernel<<<(n + 63) / 64, 64>>>(n, dx, incx, dy, incy);
}
// -----------------------------------------------------------------------------------------------------------------

static const double SENT = 7.25;  // sentinel for guard zones (use NaN for zones a kernel must not read)
static unsigned seed = 1u;
static double rnd() { seed = seed * 1664525u + 1013904223u; return ((seed >> 8) & 0xffffff) / double(0x1000000) - 0.5; }

struct Guarded {             // [guard | documented extent | guard] on the device, with a host copy of what was uploaded
  std::vector<double> host; size_t pre, len; double* dev = nullptr;
  Guarded(size_t len_, size_t guard, double fill) : host(guard + len_ + guard, fill), pre(guard), len(len_) {}
  double* data() { return dev + pre; }
  void upload() { cudaMalloc(&dev, host.size() * sizeof(double)); cudaMemcpy(dev, host.data(), host.size() * sizeof(double), cudaMemcpyHostToDevice); }
  std::vector<double> download() const { std::vector<double> h(host.size()); cudaMemcpy(h.data(), dev, h.size() * sizeof(double), cudaMemcpyDeviceToHost); return h; }
  int guard_writes(const std::vector<double>& now) const {
    int w = 0; for (size_t t = 0; t < host.size(); t++) if ((t < pre || t >= pre + len) && !(now[t] == host[t] || (std::isnan(now[t]) && std::isnan(host[t])))) w++;
    return w; }
};

int main(int argc, char** argv) {
  setvbuf(stdout, NULL, _IONBF, 0);
  if (argc < 2) { fprintf(stderr, "usage: probe swap <n> <incx> <incy>\n"); return 2; }
  std::string op = argv[1];
  if (op == "swap" && argc == 5) {
    int n = atoi(argv[2]), incx = atoi(argv[3]), incy = atoi(argv[4]), ax = std::abs(incx), ay = std::abs(incy);
    size_t lx = size_t(n - 1) * ax + 1, ly = size_t(n - 1) * ay + 1, guard = 64 + lx + ly;
    Guarded X(lx, guard, SENT), Y(ly, guard, SENT);
    for (size_t t = 0; t < lx; t++) X.host[X.pre + t] = rnd();
    for (size_t t = 0; t < ly; t++) Y.host[Y.pre + t] = rnd();
    // documented reference: element i of a vector with increment inc lives at (inc > 0 ? i : n-1-i) * |inc|
    std::vector<double> RX = X.host, RY = Y.host;
    for (int i = 0; i < n; i++) std::swap(RX[X.pre + size_t(incx > 0 ? i : n - 1 - i) * ax], RY[Y.pre + size_t(incy > 0 ? i : n - 1 - i) * ay]);
    X.upload(); Y.upload();
    lib_swap(n, X.data(), incx, Y.data(), incy);
    cudaDeviceSynchronize(); cudaError_t ce = cudaGetLastError();
    auto GX = X.download(), GY = Y.download();
    double err = 0; for (size_t t = 0; t < lx; t++) err = std::max(err, std::fabs(GX[X.pre + t] - RX[X.pre + t]));
    for (size_t t = 0; t < ly; t++) err = std::max(err, std::fabs(GY[Y.pre + t] - RY[Y.pre + t]));
    int gw = X.guard_writes(GX) + Y.guard_writes(GY);
    bool ok = ce == cudaSuccess && err == 0 && gw == 0;
    printf("r00,swap,%d,%d,%d,err=%.3g,guard_writes=%d,%s,%s\n", n, incx, incy, err, gw, ce == cudaSuccess ? "ok" : cudaGetErrorString(ce), ok ? "OK" : "WRONG");
    return 0;
  }
  fprintf(stderr, "unknown op or arguments\n"); return 2;
}
