/* ESBMC harness template: the functions under test are copied verbatim from src/accept.c by
 *   python3 <skill-dir>/scripts/verbatim.py build examples/esbmc-template examples/esbmc-template/harness.tmpl.c harness.c
 * Properties (compile with -DPROP=n):
 *   1  accept_code never accepts a residual above the tolerance          (expected: SUCCESSFUL)
 *   2  accept_code never accepts NaN                                      (expected: FAILED, counterexample rnorm = NaN)
 *   3  accept_fixed never accepts NaN or a residual above the tolerance   (expected: SUCCESSFUL)
 * Every double value is covered: nondet_double ranges over all bit patterns, NaN, Inf and subnormals included. */
#include <assert.h>
double nondet_double(void);
@@VERBATIM src/accept.c:4-8@@
@@VERBATIM src/accept.c:10-14@@
int main(void)
{
  double r = nondet_double(), tol = nondet_double();
  __ESBMC_assume(tol == tol && tol >= 0);            /* a valid tolerance (not NaN, nonnegative) */
#if PROP == 1
  if (accept_code(r, tol)) assert(!(r > tol));
#elif PROP == 2
  if (accept_code(r, tol)) assert(r == r);
#elif PROP == 3
  if (accept_fixed(r, tol)) assert(r == r && r <= tol);
#endif
  return 0;
}
