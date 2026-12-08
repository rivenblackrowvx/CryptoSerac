/*
 * victima.c — la "víctima" de la Fase 5 de CryptoSerac.
 *
 * Proyecto educativo: SOLO para atacarla en local, contra nuestro propio código.
 *
 * KyberSlash (2023-2024) fueron dos fallos en el código de referencia de Kyber:
 * en dos sitios se dividía entre q un valor que dependía de secretos:
 *   KyberSlash1  poly_tomsg:    Compress_1(w)  = ((w << 1)  + q/2) / q  & 1
 *   KyberSlash2  poly_compress: Compress_10(w) = ((w << 10) + q/2) / q  & 0x3ff
 * Si la división de la CPU tarda distinto según el dividendo, el tiempo revela w.
 * Los arreglos oficiales cambiaron la división por "multiplicar y desplazar".
 *
 * Escenario simplificado (lo explicamos en la doc):
 *   - un solo polinomio secreto s (k = 1) con coeficientes pequeños (−η..η);
 *   - el atacante elige el ciphertext con u = c (un polinomio constante), así que
 *     w_i = v_i − c·s_i (mod q), y la víctima comprime w con Compress_d.
 *   En ML-KEM real, Compress_10 se aplica al recifrar dentro de Decaps (lo que
 *   atacó KyberSlash2) y la dependencia del secreto es más indirecta.
 *
 * Variantes:
 *   0 D1_DIV    Compress_1  con división de la CPU (patrón KyberSlash1)
 *   1 D1_FIJA   Compress_1  corregida: ((2w + 1665) · 80635) >> 28
 *   2 D10_DIV   Compress_10 con división de la CPU (patrón KyberSlash2)
 *   3 D10_FIJA  Compress_10 corregida: ((w·2^10 + 1665) · 1290167) >> 32
 * En las variantes DIV el divisor está en una variable volatile: así el compilador
 * no puede cambiar la división por una multiplicación (que es lo que hace con -O2
 * cuando ve un divisor constante: por eso KyberSlash dependía del compilador y la CPU).
 */

#include <stdint.h>
#include <string.h>
#include <x86intrin.h>

#define N 256
#define Q 3329

enum { D1_DIV = 0, D1_FIJA = 1, D10_DIV = 2, D10_FIJA = 3 };

static int16_t SECRETO[N];               /* s: vive aquí dentro, el atacante no lo ve */
volatile uint32_t Q_OCULTO = Q;          /* q "desconocido" para el compilador -> emite DIV de verdad */
volatile uint32_t SUMIDERO;              /* evita que el compilador se salte el cálculo */

void victima_fijar_secreto(const int16_t *s) { memcpy(SECRETO, s, sizeof SECRETO); }

/* w = v − c·s (mod q), en tiempo constante (Barrett, sin divisiones ni ramas). */
static inline uint32_t calcular_w(uint32_t v, uint32_t c, int32_t s) {
    /* v, c < q y |s| <= 3  ->  v − c·s está en [−9984, 13312]; sumamos 4q para que sea positivo */
    uint32_t t = (uint32_t)((int32_t)v - (int32_t)c * s + 4 * Q);
    uint32_t cociente = (uint32_t)(((uint64_t)t * 1290167u) >> 32);   /* ≈ t / q   (1290167 = ⌊2^32/q⌋) */
    uint32_t r = t - cociente * Q;                                     /* en [0, 2q) */
    r -= Q & (uint32_t)(-(int32_t)(r >= Q));                           /* resta q sin `if` */
    return r;
}

/* Las cuatro versiones de Compress_d para un coeficiente w en [0, q). */
static inline uint32_t d1_div(uint32_t w)   { return (((w << 1) + Q / 2) / Q_OCULTO) & 1; }
static inline uint32_t d1_fija(uint32_t w)  { return ((((w << 1) + 1665) * 80635u) >> 28) & 1; }
static inline uint32_t d10_div(uint32_t w)  { return (((w << 10) + Q / 2) / Q_OCULTO) & 0x3ff; }
static inline uint32_t d10_fija(uint32_t w) { return (uint32_t)((((uint64_t)(w << 10) + 1665) * 1290167u) >> 32) & 0x3ff; }

uint32_t victima_coef(uint32_t w, int variante) {
    switch (variante) {
        case D1_DIV:  return d1_div(w);
        case D1_FIJA: return d1_fija(w);
        case D10_DIV: return d10_div(w);
        default:      return d10_fija(w);
    }
}

/* "Descifrado" de juguete: out_i = Compress_d(v_i − c·s_i). Un bucle por variante
   para que la rama sobre `variante` no quede dentro del bucle medido. */
void victima_procesar(int variante, uint32_t c, const uint16_t *v, uint16_t *out) {
    switch (variante) {
        case D1_DIV:  for (int i = 0; i < N; i++) out[i] = (uint16_t)d1_div(calcular_w(v[i], c, SECRETO[i]));   break;
        case D1_FIJA: for (int i = 0; i < N; i++) out[i] = (uint16_t)d1_fija(calcular_w(v[i], c, SECRETO[i]));  break;
        case D10_DIV: for (int i = 0; i < N; i++) out[i] = (uint16_t)d10_div(calcular_w(v[i], c, SECRETO[i]));  break;
        default:      for (int i = 0; i < N; i++) out[i] = (uint16_t)d10_fija(calcular_w(v[i], c, SECRETO[i])); break;
    }
}

/* ------------------------------------------------------------------------- */
/* Medición: n llamadas; en la k-ésima usamos la entrada `indices[k]` de la   */
/* tabla (cs, vs). Contamos con el TSC (rdtsc/rdtscp) rodeado de `lfence`     */
/* para que la CPU no adelante ni retrase instrucciones fuera de la ventana.  */
/* ------------------------------------------------------------------------- */
void victima_medir(int variante, const uint16_t *cs, const uint16_t *vs, const uint32_t *indices,
                   uint64_t n, uint32_t *ciclos) {
    uint16_t out[N];
    uint16_t copia[N];
    unsigned aux;
    for (uint64_t k = 0; k < n; k++) {
        uint32_t i = indices[k];
        /* Copiamos el ciphertext a un búfer local ANTES de empezar a cronometrar.
           Sin esto medíamos también si la entrada estaba en la caché o no: la clase
           "fija" (siempre la misma entrada, siempre en caché) salía más rápida que la
           "aleatoria" incluso en la versión corregida. Un falso positivo de manual. */
        memcpy(copia, vs + (uint64_t)i * N, sizeof copia);
        uint32_t c = cs[i];
        _mm_lfence();
        uint64_t t0 = __rdtsc();
        _mm_lfence();
        victima_procesar(variante, c, copia, out);
        uint64_t t1 = __rdtscp(&aux);
        _mm_lfence();
        ciclos[k] = (uint32_t)(t1 - t0);
        SUMIDERO ^= out[0] ^ out[N - 1];
    }
}

/* ------------------------------------------------------------------------- */
/* Oráculo REDUCIDO: la víctima procesa UN solo coeficiente (posición `pos`)  */
/* por llamada. En una CPU "en orden" (como el Cortex-A7 de la Raspberry Pi 2 */
/* donde se demostró KyberSlash) las latencias de las 256 divisiones se suman */
/* una detrás de otra y cada coeficiente se nota por separado. En los núcleos */
/* "fuera de orden" de un portátil moderno, las divisiones de coeficientes    */
/* vecinos se solapan y la contribución de cada una se mezcla con las demás.  */
/* Este modo aísla un coeficiente para estudiar la fuga sin ese solapamiento. */
/* vs aquí es un array de ESCALARES: el valor de v en la posición atacada.    */
/* ------------------------------------------------------------------------- */
#define MEDIR_UNO(FUNC)                                                          \
    for (uint64_t k = 0; k < n; k++) {                                           \
        uint32_t i = indices[k];                                                 \
        uint32_t v = vs[i], c = cs[i];                                           \
        _mm_lfence();                                                            \
        uint64_t t0 = __rdtsc();                                                 \
        _mm_lfence();                                                            \
        /* Barreras para el COMPILADOR: sin ellas, gcc puede sacar la división   \
           fuera de la ventana medida (para él, rdtsc no tiene nada que ver con  \
           la aritmética). Así v y c "dependen" de t0 y r debe estar antes de t1. */\
        __asm__ volatile("" : "+r"(v), "+r"(c) : "r"(t0));                       \
        uint32_t r = FUNC(calcular_w(v, c, s));                                  \
        __asm__ volatile("" : : "r"(r) : "memory");                              \
        uint64_t t1 = __rdtscp(&aux);                                            \
        _mm_lfence();                                                            \
        ciclos[k] = (uint32_t)(t1 - t0);                                         \
        SUMIDERO ^= r;                                                           \
    }

void victima_medir_uno(int variante, uint32_t pos, const uint16_t *cs, const uint16_t *vs,
                       const uint32_t *indices, uint64_t n, uint32_t *ciclos) {
    unsigned aux;
    int32_t s = SECRETO[pos & (N - 1)];
    switch (variante) {   /* la rama sobre la variante queda FUERA del bucle medido */
        case D1_DIV:  MEDIR_UNO(d1_div);   break;
        case D1_FIJA: MEDIR_UNO(d1_fija);  break;
        case D10_DIV: MEDIR_UNO(d10_div);  break;
        default:      MEDIR_UNO(d10_fija); break;
    }
}

/* Salidas de un lote (para los tests: las cuatro variantes deben coincidir con FIPS 203). */
void victima_procesar_lote(int variante, const uint16_t *cs, const uint16_t *vs, uint64_t n, uint16_t *outs) {
    for (uint64_t k = 0; k < n; k++) victima_procesar(variante, cs[k], vs + k * N, outs + k * N);
}
