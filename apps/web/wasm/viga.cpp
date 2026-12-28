// Viga de concreto simplemente apoyada, en C++ compilado a WebAssembly para la calculadora de la portada (#210).
//
// Es una traducción línea a línea de verificar() en packages/motor-concreto/src/viga.py: mismas constantes, mismo
// orden de cálculo, mismas verificaciones. No es un motor aparte: si cambia viga.py hay que cambiar este archivo,
// recompilar (wasm/compilar.sh) y regenerar la paridad (wasm/generar_paridad.py). El CI lo exige con dos pruebas:
// packages/motor-concreto/tests/test_paridad_viga_wasm.py (Python contra la tabla) y wasm/paridad.test.mjs
// (WebAssembly contra la misma tabla, y el .wasm compilado desde esta versión del .cpp).
//
// Sin biblioteca estándar: se compila con --target=wasm32 -nostdlib, así que la raíz cuadrada es la instrucción
// f64.sqrt de WebAssembly (__builtin_sqrt) y no hay excepciones ni memoria dinámica.

namespace {

constexpr double PI = 3.14159265358979323846;
constexpr double PHI_FLEXION = 0.90;             // C.9.3.2.1
constexpr double PHI_CORTANTE = 0.75;            // C.9.3.2.3
constexpr double EPS_CU = 0.003;                 // C.10.2.3
constexpr double EPS_T_MIN = 0.005;              // C.10.3.4
constexpr double ALTURA_MIN_SIMPLE_L_SOBRE = 16.0;   // Tabla C.9.5(a)
constexpr double PESO_UNIT_CONCRETO_KN_M3 = 2400 * 9.8 / 1000;   // 23,52 kN/m³ (B.3.2)
constexpr double FYT_MAX_CORTANTE_MPA = 420.0;   // C.11.4.2

double inf() { return __builtin_inf(); }
double raiz(double x) { return __builtin_sqrt(x); }
double mayor(double a, double b) { return a > b ? a : b; }
double menor(double a, double b) { return a < b ? a : b; }
bool finito(double x) { return x == x && x != inf() && x != -inf(); }

// Tabla C.3.5.3-2: diámetro nominal en mm según el número de la barra; 0 si el número no existe.
double diametro_mm(int numero) {
  switch (numero) {
    case 3: return 9.5;   case 4: return 12.7;  case 5: return 15.9;  case 6: return 19.1;
    case 7: return 22.2;  case 8: return 25.4;  case 9: return 28.7;  case 10: return 32.3;
    case 11: return 35.8; case 14: return 43.0; case 18: return 57.3;
    default: return 0.0;
  }
}
double area_mm2(int numero) { const double d = diametro_mm(numero); return PI / 4 * d * d; }

double beta1(double fc) { return menor(0.85, mayor(0.65, 0.85 - 0.05 * (fc - 28.0) / 7.0)); }   // C.10.2.7.3

// Salida: 6 valores generales y 9 verificaciones de 3 valores (demanda, capacidad, cumple). En la verificación de
// Av,mín, cumple = -1 significa que no aplica (Vu ≤ φVc/2, C.11.4.6.1), igual que en Python donde no se agrega.
constexpr int N_VERIF = 9;
double salida[6 + 3 * N_VERIF];

void poner(int i, double demanda, double capacidad, bool cumple) {
  salida[6 + 3 * i] = demanda;
  salida[6 + 3 * i + 1] = capacidad;
  salida[6 + 3 * i + 2] = cumple ? 1.0 : 0.0;
}

}  // namespace

extern "C" {

__attribute__((export_name("salida"))) double* puntero_salida() { return salida; }

// Devuelve 1 si calculó y 0 si las entradas no son válidas (las mismas que rechaza Seccion/Cargas/Materiales).
__attribute__((export_name("verificar_viga")))
int verificar_viga(double b, double h, int barras_n, int barras_dia, int estribo_dia, double estribo_s, int ramas,
                   double recubrimiento, double fc, double fy, double fyt, double muerta, double viva, double luz_m) {
  const double db = diametro_mm(barras_dia), de = diametro_mm(estribo_dia);
  const bool positivos = finito(b) && b > 0 && finito(h) && h > 0 && finito(estribo_s) && estribo_s > 0 &&
                         finito(fc) && fc > 0 && finito(fy) && fy > 0 && finito(fyt) && fyt > 0 &&
                         finito(luz_m) && luz_m > 0;
  if (!positivos || db == 0 || de == 0 || barras_n < 1 || ramas < 1 || !finito(recubrimiento) || recubrimiento < 0 ||
      !finito(muerta) || muerta < 0 || !finito(viva) || viva < 0)
    return 0;
  const double d = h - recubrimiento - de - db / 2;
  if (d <= 0) return 0;
  const double As = barras_n * area_mm2(barras_dia);
  const double Av = ramas * area_mm2(estribo_dia);

  // combinacion_ultima: B.2.4-1 y B.2.4-2, D incluye el peso propio
  const double D = muerta + PESO_UNIT_CONCRETO_KN_M3 * b / 1000 * h / 1000;
  const double wu = mayor(1.4 * D, 1.2 * D + 1.6 * viva);
  const double Mu = wu * luz_m * luz_m / 8;
  const double Vu = wu * (luz_m / 2 - d / 1000);

  // momento_nominal
  const double a = As * fy / (0.85 * fc * b);
  const double phiMn = PHI_FLEXION * (As * fy * (d - a / 2) / 1e6);
  const double c = a / beta1(fc);
  const double eps_t = c > 0 ? EPS_CU * (d - c) / c : inf();
  poner(0, Mu, phiMn, phiMn >= Mu);
  poner(1, EPS_T_MIN, eps_t, eps_t >= EPS_T_MIN);
  const double as_min = mayor(raiz(fc) / (4 * fy), 1.4 / fy) * b * d;   // C.10.5.1
  poner(2, as_min, As, As >= as_min);

  // espaciamiento_libre, C.7.6.1
  const double ancho = b - 2 * (recubrimiento + de);
  const double libre = barras_n > 1 ? (ancho - barras_n * db) / (barras_n - 1) : inf();
  const double libre_min = mayor(db, 25.0);
  poner(3, libre_min, libre, libre >= libre_min);

  const double r = raiz(fc);
  const double fyt_c = menor(fyt, FYT_MAX_CORTANTE_MPA);
  const double Vc = 0.17 * r * b * d / 1000;               // C.11.2.1.1
  const double Vs = Av * fyt_c * d / estribo_s / 1000;     // C.11.4.7.2
  const double phiVn = PHI_CORTANTE * (Vc + Vs);
  poner(4, Vu, phiVn, phiVn >= Vu);
  const double Vs_max = 0.66 * r * b * d / 1000;           // C.11.4.7.9
  poner(5, Vs, Vs_max, Vs <= Vs_max);
  const double s_max = Vs <= 0.33 * r * b * d / 1000 ? menor(d / 2, 600.0) : menor(d / 4, 300.0);   // C.11.4.5.1
  poner(6, estribo_s, s_max, estribo_s <= s_max);

  bool cumple = salida[8] > 0 && salida[11] > 0 && salida[14] > 0 && salida[17] > 0 && salida[20] > 0 &&
                salida[23] > 0 && salida[26] > 0;
  if (Vu > PHI_CORTANTE * Vc / 2) {                         // C.11.4.6.1
    const double av_min = mayor(0.062 * r * b * estribo_s / fyt_c, 0.35 * b * estribo_s / fyt_c);   // C.11.4.6.3
    poner(7, av_min, Av, Av >= av_min);
    cumple = cumple && Av >= av_min;
  } else {
    poner(7, 0, 0, false);
    salida[6 + 3 * 7 + 2] = -1;
  }

  const double h_min = luz_m * 1000 / ALTURA_MIN_SIMPLE_L_SOBRE * (0.4 + fy / 700.0);   // Tabla C.9.5(a) y su nota
  poner(8, h_min, h, h >= h_min);
  cumple = cumple && h >= h_min;

  salida[0] = wu; salida[1] = Mu; salida[2] = Vu; salida[3] = d; salida[4] = cumple ? 1 : 0; salida[5] = N_VERIF;
  return 1;
}

}  // extern "C"
