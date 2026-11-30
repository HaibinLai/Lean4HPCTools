/* Toy library code for the ESBMC example: a mixed-precision IR acceptance test in the style found in real solvers.
 * accept_code: the residual is accepted unless it is larger than the tolerance -- !(r > tol) -- so NaN is accepted.
 * accept_fixed: r <= tol is false for NaN. */
int accept_code(double rnorm, double tol)
{
  if (!(rnorm > tol)) return 1;
  return 0;
}

int accept_fixed(double rnorm, double tol)
{
  if (rnorm <= tol) return 1;
  return 0;
}
