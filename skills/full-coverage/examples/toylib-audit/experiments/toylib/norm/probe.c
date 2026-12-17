/* toylib T001: toy_norm under exact 2^k scaling.  Build: cc probe.c -I$SRC -L$BUILD -ltoy */
#include <stdio.h>
#include "toy.h"
int main(void) {
  for (int k = 500; k <= 520; k += 10) {
    double x[2] = {0x1p0, 0x1p0};
    x[0] = x[1] = __builtin_ldexp(1.0, k);
    double n = toy_norm(2, x);
    printf("k=%d norm=%a\n", k, n);
  }
  return 0;
}
