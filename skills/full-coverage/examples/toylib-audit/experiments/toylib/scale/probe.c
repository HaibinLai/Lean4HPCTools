/* toylib T010: toy_scale with alpha = 0 and a NaN entry. */
#include <math.h>
#include <stdio.h>
#include "toy_util.h"
int main(void) {
  double x[3] = {1.0, NAN, 2.0};
  toy_scale(3, 0.0, x);
  printf("x = %g %g %g\n", x[0], x[1], x[2]);
  return 0;
}
