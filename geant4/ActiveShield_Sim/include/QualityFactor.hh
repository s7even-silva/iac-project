// Factor de calidad Q(L) de ICRP 60 (1991), con L el LET no restringido en
// agua en keV/um. ICRP 123 lo recomienda para astronautas en lugar de los w_R
// de ICRP 103 (plan_barrido.md, seccion 4).
#ifndef QualityFactor_h
#define QualityFactor_h 1

#include <cmath>

inline double QualityFactorICRP60(double letKeVPerUm)
{
  if (letKeVPerUm < 10.) return 1.;
  if (letKeVPerUm <= 100.) return 0.32 * letKeVPerUm - 2.2;
  return 300. / std::sqrt(letKeVPerUm);
}

#endif
