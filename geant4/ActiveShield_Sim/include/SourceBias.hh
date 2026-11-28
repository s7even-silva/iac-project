// Fuente de la esfera y su sesgo con mezcla defensiva (R5; P5 de
// docs/bitacora/plan_piloto.md).
//
// Cada primario nace en un punto uniforme de la esfera fuente con direccion
// de ley coseno respecto de la normal interior: fluencia isotropa dentro de
// la esfera, que es lo que supone el peso pi R^2 Phi. Con el sesgo, una
// fraccion 1 - alfa de los primarios toma en cambio una direccion uniforme
// (en angulo solido) dentro del cono que subtiende una esfera blanco desde
// su punto de partida, y cada primario lleva el peso
//     w = p_coseno / (alfa p_coseno + (1 - alfa) q_cono) <= 1/alfa.
// La mezcla es positiva donde la ley coseno lo es (mezcla defensiva,
// Hesterberg 1995), asi que E[w f] = E_coseno[f] para cualquier f, tambien
// con trayectorias curvadas por el campo. Con la energia y el campo cambia
// solo la eficiencia, que mide P5.
#ifndef SourceBias_h
#define SourceBias_h 1

#include "G4PhysicalConstants.hh"
#include "G4ThreeVector.hh"
#include "Randomize.hh"

#include <algorithm>
#include <cmath>

// Punto uniforme en la esfera de radio `radius` y direccion entrante: ley
// coseno (cosine) o hacia el centro (radial, el historico de la v1).
inline void SampleSourcePoint(G4ThreeVector& pos, G4ThreeVector& dir, G4double radius, G4bool cosine)
{
  const G4double cosTheta = 2*G4UniformRand() - 1.0;
  const G4double sinTheta = std::sqrt(1 - cosTheta*cosTheta);
  const G4double phi = CLHEP::twopi * G4UniformRand();
  const G4ThreeVector onSphere(sinTheta*std::cos(phi), sinTheta*std::sin(phi), cosTheta);
  pos = onSphere * radius;
  if (!cosine) {
    dir = -onSphere;
    return;
  }
  const G4double cosA = std::sqrt(G4UniformRand());
  const G4double sinA = std::sqrt(1. - cosA*cosA);
  const G4double psi = CLHEP::twopi * G4UniformRand();
  const G4ThreeVector u = onSphere.orthogonal().unit();
  const G4ThreeVector v = onSphere.cross(u);
  dir = -(cosA*onSphere) + sinA*(std::cos(psi)*u + std::sin(psi)*v);
}

struct SourceBias {
  G4ThreeVector center;  // centro de la esfera blanco (el generador pone el del fantoma)
  G4double radius = 0.;  // radio de la esfera blanco; 0: sin sesgo
  G4double alpha = 1.;   // fraccion de primarios con ley coseno pura

  G4bool Active() const { return radius > 0.; }

  // La esfera blanco dentro de la fuente: todo el cono entra (p_coseno > 0).
  G4bool InsideSource(G4double sourceRadius) const { return center.mag() + radius < sourceRadius; }

  // Con probabilidad 1 - alfa cambia dir (de ley coseno) por una direccion
  // uniforme en el cono hacia la esfera blanco. Devuelve el peso.
  G4double Apply(const G4ThreeVector& pos, G4ThreeVector& dir) const
  {
    if (G4UniformRand() >= alpha) {
      const G4ThreeVector axis = (center - pos).unit();
      const G4double cosT = 1. - ConeDepth(pos)*G4UniformRand();
      const G4double sinT = std::sqrt((1. - cosT)*(1. + cosT));
      const G4double phi = CLHEP::twopi * G4UniformRand();
      const G4ThreeVector u = axis.orthogonal().unit();
      dir = cosT*axis + sinT*(std::cos(phi)*u + std::sin(phi)*axis.cross(u));
    }
    return Weight(pos, dir);
  }

  // p_coseno/p_mezcla de la direccion dir que parte de pos, en la esfera fuente.
  G4double Weight(const G4ThreeVector& pos, const G4ThreeVector& dir) const
  {
    const G4double pCos = std::max(-dir.dot(pos.unit()), 0.) / CLHEP::pi;
    if (pCos == 0.) return 0.;
    const G4double depth = ConeDepth(pos);
    const G4double q = dir.dot((center - pos).unit()) >= 1. - depth ? 1./(CLHEP::twopi*depth) : 0.;
    return pCos / (alpha*pCos + (1. - alpha)*q);
  }

  // 1 - cos del semiangulo del cono visto desde pos, sin cancelacion en conos chicos.
  G4double ConeDepth(const G4ThreeVector& pos) const
  {
    const G4double s2 = radius*radius / (center - pos).mag2();
    return s2 / (1. + std::sqrt(1. - s2));
  }
};

#endif
