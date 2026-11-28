// Test del sesgo de la fuente (R5, P5; include/SourceBias.hh), con el mismo
// codigo que usa el generador y sin Geant4 corriendo: rectas en el vacio.
//
// Con y sin sesgo, la fuente tiene que dar la fluencia isotropa de la
// esfera. Para una esfera de prueba de radio b dentro de la fuente de radio
// R, la fraccion ponderada de primarios cuya recta la cruza es (b/R)^2 y la
// cuerda media ponderada por primario es 4 b^3 / (3 R^2) (Cauchy). Las
// esferas de prueba estan en el blanco, alrededor de el y lejos de el (solo
// la alcanzan las direcciones de ley coseno, con peso 1/alfa). Ademas: la
// media de los pesos es 1, ninguno pasa 1/alfa, y en el blanco el sesgo
// reduce la varianza (la razon por la que existe).
//
// T1 de plan_barrido.md (seccion 8), con el mismo codigo: la posicion es
// uniforme en la esfera (cos theta y phi uniformes) y cos alfa respecto de la
// normal interior tiene densidad 2 cos alfa (CDF c^2), por Kolmogorov-Smirnov
// al 0.1%; en modo radial, la direccion es exactamente -posicion/R.
#include "SourceBias.hh"

#include "G4ThreeVector.hh"
#include "Randomize.hh"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

namespace {

struct Moments {
  double n = 0., s = 0., s2 = 0.;
  void Add(double x) { n += 1.; s += x; s2 += x*x; }
  double Mean() const { return s/n; }
  double Variance() const { return s2/n - Mean()*Mean(); }
  double Se() const { return std::sqrt(Variance()/n); }
};

int gFailures = 0;

void Check(bool ok, const char* mode, const char* what, double got, double expected, double se)
{
  std::printf("%-10s %-28s %.6g frente a %.6g (SE %.2g)%s\n", mode, what, got, expected, se, ok ? "" : "  FALLA");
  if (!ok) ++gFailures;
}

// Estadistico de Kolmogorov-Smirnov de la muestra x frente a la CDF cdf.
template <class Cdf>
double KolmogorovSmirnov(std::vector<double> x, Cdf cdf)
{
  std::sort(x.begin(), x.end());
  const double n = static_cast<double>(x.size());
  double d = 0.;
  for (std::size_t i = 0; i < x.size(); ++i) {
    const double f = cdf(x[i]);
    d = std::max({d, (i + 1.)/n - f, f - i/n});
  }
  return d;
}

// T1: ley coseno y posicion uniforme (KS al 0.1%), y el modo radial.
void CheckSourceLaw(double radius)
{
  const int n = 200000;
  const double critical = std::sqrt(-std::log(0.0005)/2.)/std::sqrt(n);  // alfa = 0.001
  std::vector<double> cosAlpha, cosTheta, phi;
  double worstRadius = 0.;
  for (int i = 0; i < n; ++i) {
    G4ThreeVector pos, dir;
    SampleSourcePoint(pos, dir, radius, true);
    cosAlpha.push_back(-dir.dot(pos.unit()));
    cosTheta.push_back(pos.cosTheta());
    phi.push_back(pos.phi() < 0. ? pos.phi() + CLHEP::twopi : pos.phi());
    worstRadius = std::max(worstRadius, std::abs(pos.mag()/radius - 1.));
  }
  const double dAlpha = KolmogorovSmirnov(cosAlpha, [](double c) { return c*c; });
  const double dTheta = KolmogorovSmirnov(cosTheta, [](double c) { return 0.5*(c + 1.); });
  const double dPhi = KolmogorovSmirnov(phi, [](double p) { return p/CLHEP::twopi; });
  Check(dAlpha < critical, "T1", "KS de cos alfa (CDF c^2)", dAlpha, critical, 0.);
  Check(dTheta < critical, "T1", "KS de cos theta (uniforme)", dTheta, critical, 0.);
  Check(dPhi < critical, "T1", "KS de phi (uniforme)", dPhi, critical, 0.);
  Check(worstRadius < 1e-12, "T1", "|pos|/R - 1", worstRadius, 0., 0.);
  double worstRadial = 0.;
  for (int i = 0; i < 1000; ++i) {
    G4ThreeVector pos, dir;
    SampleSourcePoint(pos, dir, radius, false);
    worstRadial = std::max(worstRadial, (dir + pos/radius).mag());
  }
  Check(worstRadial < 1e-12, "T1", "radial: |dir + pos/R|", worstRadial, 0., 0.);
}

// Cuerda de la recta (pos, dir) en la esfera (c, b), con pos fuera de ella.
double Chord(const G4ThreeVector& pos, const G4ThreeVector& dir, const G4ThreeVector& c, double b)
{
  const G4ThreeVector d = pos - c;
  const double half = dir.dot(d);
  const double disc = half*half - (d.mag2() - b*b);
  return disc > 0. && half < 0. ? 2.*std::sqrt(disc) : 0.;
}

}  // namespace

int main()
{
  CLHEP::HepRandom::setTheSeed(20261127);
  const double R = 16.;
  SourceBias bias;
  bias.center = G4ThreeVector(2., 0., 0.5);
  bias.radius = 1.;
  bias.alpha = 0.1;
  if (!bias.InsideSource(R) || SourceBias{G4ThreeVector(15.5, 0., 0.), 1., 0.5}.InsideSource(R)) {
    std::printf("FALLA: InsideSource\n");
    return 1;
  }
  struct Probe { const char* name; G4ThreeVector c; double b; };
  const Probe probes[] = {{"blanco", bias.center, 1.},
                          {"alrededor", bias.center + G4ThreeVector(0.5, -0.5, 0.), 3.},
                          {"lejos", G4ThreeVector(-7., 4., -3.), 2.}};
  const int n = 2000000;
  double chordVariance[2] = {0., 0.};
  for (int biased = 0; biased < 2; ++biased) {
    const char* mode = biased ? "con sesgo" : "sin sesgo";
    Moments weights, hits[3], chords[3];
    double wMin = 1e300, wMax = 0.;
    for (int i = 0; i < n; ++i) {
      G4ThreeVector pos, dir;
      SampleSourcePoint(pos, dir, R, true);
      const double w = biased ? bias.Apply(pos, dir) : 1.;
      weights.Add(w);
      wMin = std::min(wMin, w);
      wMax = std::max(wMax, w);
      for (int k = 0; k < 3; ++k) {
        const double l = Chord(pos, dir, probes[k].c, probes[k].b);
        hits[k].Add(l > 0. ? w : 0.);
        chords[k].Add(w*l);
      }
    }
    Check(std::abs(weights.Mean() - 1.) < 5.*weights.Se() + 1e-12, mode, "media de los pesos", weights.Mean(), 1.,
          weights.Se());
    Check(wMin > 0. && wMax <= 1./bias.alpha*(1. + 1e-12), mode, "peso maximo (<= 1/alfa)", wMax, 1./bias.alpha, 0.);
    for (int k = 0; k < 3; ++k) {
      const double b = probes[k].b;
      char what[64];
      std::snprintf(what, sizeof what, "fraccion que cruza %s", probes[k].name);
      Check(std::abs(hits[k].Mean() - b*b/(R*R)) < 5.*hits[k].Se(), mode, what, hits[k].Mean(), b*b/(R*R),
            hits[k].Se());
      std::snprintf(what, sizeof what, "cuerda media en %s", probes[k].name);
      const double expected = 4.*b*b*b/(3.*R*R);
      Check(std::abs(chords[k].Mean() - expected) < 5.*chords[k].Se(), mode, what, chords[k].Mean(), expected,
            chords[k].Se());
    }
    chordVariance[biased] = chords[0].Variance();
  }
  const double gain = chordVariance[0]/chordVariance[1];
  Check(gain > 100., "", "varianza en el blanco: sin/con", gain, 100., 0.);
  CheckSourceLaw(R);
  if (gFailures) {
    std::printf("FALLA source_bias: %d comprobaciones\n", gFailures);
    return 1;
  }
  std::printf("OK source_bias\n");
  return 0;
}
