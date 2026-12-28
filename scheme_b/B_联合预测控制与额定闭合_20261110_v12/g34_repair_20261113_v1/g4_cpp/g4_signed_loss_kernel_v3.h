/* Additive signed loss surface kernel v3 (for H22 V6d-Full-10A).
   Preserves exact C ABI of g4_signed_loss_kernel_v1.h and v2.h while upgrading
   temperature interpolation from linear to 4-point Fritsch-Carlson PCHIP (verified on
   Route A v6d_diag1 T=80C pure 1D slice: -0.95% vs +2.85% linear, and v5 blind
   (80,0,+-41,+-350): +1.18%..+1.43% vs +5.36%..+6.12% linear):
   - Speed |w|: precomputed Log-Log Fritsch-Carlson PCHIP on each signed half-axis
     (with Steinmetz/power-law low-speed extrapolation below w0 and identical smooth
     quadratic-center zero-speed drag regularization below reg).
   - Temperature T: Fritsch-Carlson PCHIP along T (uses exact local <=4-node stencil,
     bit-identical to full-array PCHIP; short-circuits to 1 slice on exact T nodes).
   - Id: linear on bracketing cell.
   - Iq: one-sided Fritsch-Carlson PCHIP split at Iq=0 (uses exact local <=4-node
     stencil on the active half-axis, bit-identical to full-array PCHIP while keeping
     per-eval runtime fast for online real-time closed-loop latency budgets).
   Strictly passive (P >= 0), exact at all measured grid nodes, zero heap allocation in eval. */
struct LossGrid {
 int n[4], negative, iq_zero;
 double ax[4][64], reg;
 double *value;
 double *log_w_val;   /* log(P) at each node when half-axis is strictly positive */
 double *log_w_slope; /* d(log P)/d(log |w|) Fritsch-Carlson PCHIP slope along half-axis */
 unsigned char *log_w_ok; /* per (T, Id, Iq, sign, comp): 1 if all half-axis values > 0 */
};
struct LossPlant { Plant base; const LossGrid *loss[3]; };

static size_t signed_offset(const LossGrid *g, int T, int id, int iq, int rpm) {
 return 3*((((size_t)T*g->n[1]+id)*g->n[2]+iq)*g->n[3]+rpm);
}
static size_t fiber_flag_offset(const LossGrid *g, int T, int id, int iq, int sign, int comp) {
 return 3*(2*(((size_t)T*g->n[1]+id)*g->n[2]+iq)+(size_t)sign)+(size_t)comp;
}

static double pchip_end_slope(double h0, double h1, double d0, double d1) {
 double s = ((2.0*h0 + h1)*d0 - h0*d1) / (h0 + h1);
 if (s*d0 <= 0.0) return 0.0;
 if (d0*d1 <= 0.0 && fabs(s) > fabs(3.0*d0)) return 3.0*d0;
 return s;
}

static void pchip_slopes(int m, const double *x, const double *y, double *slope) {
 if (m <= 1) { if (m == 1) slope[0] = 0.0; return; }
 if (m == 2) {
  double d0 = (y[1] - y[0]) / (x[1] - x[0]);
  slope[0] = d0; slope[1] = d0;
  return;
 }
 double h[64], d[64];
 for (int i = 0; i < m - 1; i++) {
  h[i] = x[i+1] - x[i];
  d[i] = (y[i+1] - y[i]) / h[i];
 }
 for (int i = 1; i < m - 1; i++) {
  if (d[i-1]*d[i] > 0.0) {
   double w1 = 2.0*h[i] + h[i-1];
   double w2 = h[i] + 2.0*h[i-1];
   slope[i] = (w1 + w2) / (w1/d[i-1] + w2/d[i]);
  } else {
   slope[i] = 0.0;
  }
 }
 slope[0] = pchip_end_slope(h[0], h[1], d[0], d[1]);
 slope[m-1] = pchip_end_slope(h[m-2], h[m-3], d[m-2], d[m-3]);
}

static double hermite_eval(double x0, double x1, double y0, double y1, double m0, double m1, double x) {
 double h = x1 - x0;
 double t = (x - x0) / h;
 double t2 = t*t, t3 = t2*t;
 double h00 = 2.0*t3 - 3.0*t2 + 1.0;
 double h10 = t3 - 2.0*t2 + t;
 double h01 = -2.0*t3 + 3.0*t2;
 double h11 = t3 - t2;
 return h00*y0 + h10*h*m0 + h01*y1 + h11*h*m1;
}

static double pchip_1d_eval(int m, const double *x, const double *y, double q) {
 if (m <= 1) return y[0];
 if (m == 2) {
  double t = (q - x[0]) / (x[1] - x[0]);
  return (1.0 - t)*y[0] + t*y[1];
 }
 double slope[64];
 pchip_slopes(m, x, y, slope);
 int i = 0;
 while (i < m - 2 && q >= x[i+1]) i++;
 double val = hermite_eval(x[i], x[i+1], y[i], y[i+1], slope[i], slope[i+1], q);
 double lo = y[i] < y[i+1] ? y[i] : y[i+1];
 double hi = y[i] > y[i+1] ? y[i] : y[i+1];
 if (val < lo) val = lo;
 if (val > hi) val = hi;
 return val;
}

/* Compute minimal exact Fritsch-Carlson PCHIP stencil [s0, s1] (at most 4 nodes, or 1 if exact hit).
   Mathematically identical to evaluating pchip_1d_eval on the entire m-point axis. */
static void pchip_local_window(int m, const double *x, double q, int *s0, int *s1) {
 if (m <= 1) { *s0 = 0; *s1 = 0; return; }
 int i = 0;
 while (i < m - 2 && q >= x[i+1]) i++;
 if (fabs(q - x[i]) <= 1e-12) { *s0 = i; *s1 = i; return; }
 if (fabs(q - x[i+1]) <= 1e-12) { *s0 = i + 1; *s1 = i + 1; return; }
 if (m == 2) { *s0 = 0; *s1 = 1; return; }
 *s0 = (i == 0) ? 0 : ((i == m - 2) ? (m - 3) : (i - 1));
 *s1 = (i == m - 2) ? (m - 1) : ((i == 0) ? 2 : (i + 2));
}

static void signed_low_v3(const LossGrid *g, int it, int id, int iq, int positive, double w, double *out) {
 int nc = g->negative;
 int i0 = positive ? nc : nc - 1;
 int i1 = positive ? nc + 1 : nc - 2;
 double w0 = fabs(g->ax[3][i0]), w1 = fabs(g->ax[3][i1]);
 const double *p0 = g->value + signed_offset(g, it, id, iq, i0);
 const double *p1 = g->value + signed_offset(g, it, id, iq, i1);
 for (int k = 0; k < 3; k++) {
  if (k >= 1) {
   double b = (p1[k]/w1 - p0[k]/w0) / (w1 - w0);
   double a = p0[k]/w0 - b*w0;
   if (isfinite(a) && isfinite(b) && a >= 0.0 && b >= 0.0) {
    out[k] = w*(a + b*w);
    continue;
   }
  }
  if (g->log_w_ok[fiber_flag_offset(g, it, id, iq, positive, k)]) {
   double s0 = g->log_w_slope[signed_offset(g, it, id, iq, i0) + k];
   if (!isfinite(s0)) s0 = 2.0;
   if (s0 < 1.0) s0 = 1.0;
   if (s0 > 2.0) s0 = 2.0;
   out[k] = p0[k] * pow(w / w0, s0);
  } else {
   out[k] = p0[k] * (w / w0) * (w / w0);
  }
 }
}

static void speed_fiber_eval(const LossGrid *g, int it, int id, int iq, int positive,
                             double xw, double w, double log_w, int speed_idx, double f_speed, double *v) {
 int nc = g->negative;
 int i0 = positive ? nc : nc - 1;
 double w0 = fabs(g->ax[3][i0]);
 if (w >= w0) {
  int i_lo = speed_idx;
  int i_hi = speed_idx + 1;
  int a_idx = positive ? i_lo : i_hi;
  int b_idx = positive ? i_hi : i_lo;
  double la = log(fabs(g->ax[3][a_idx]));
  double lb = log(fabs(g->ax[3][b_idx]));
  const double *lva = g->log_w_val + signed_offset(g, it, id, iq, a_idx);
  const double *lvb = g->log_w_val + signed_offset(g, it, id, iq, b_idx);
  const double *lsa = g->log_w_slope + signed_offset(g, it, id, iq, a_idx);
  const double *lsb = g->log_w_slope + signed_offset(g, it, id, iq, b_idx);
  const double *p_lo = g->value + signed_offset(g, it, id, iq, i_lo);
  const double *p_hi = g->value + signed_offset(g, it, id, iq, i_hi);
  for (int k = 0; k < 3; k++) {
   if (g->log_w_ok[fiber_flag_offset(g, it, id, iq, positive, k)]) {
    double ly = hermite_eval(la, lb, lva[k], lvb[k], lsa[k], lsb[k], log_w);
    double ylo = lva[k] < lvb[k] ? lva[k] : lvb[k];
    double yhi = lva[k] > lvb[k] ? lva[k] : lvb[k];
    if (ly < ylo) ly = ylo;
    if (ly > yhi) ly = yhi;
    v[k] = exp(ly);
   } else {
    v[k] = (1.0 - f_speed)*p_lo[k] + f_speed*p_hi[k];
   }
  }
 } else {
  signed_low_v3(g, it, id, iq, positive, w, v);
  if (w < g->reg) {
   double a[3], b[3], u = w / g->reg, h = u*u*(3.0 - 2.0*u);
   signed_low_v3(g, it, id, iq, 0, g->reg, a);
   signed_low_v3(g, it, id, iq, 1, g->reg, b);
   for (int k = 0; k < 3; k++) {
    double m_reg = a[k] < b[k] ? a[k] : b[k];
    v[k] = (1.0 - h)*m_reg*u*u + h*v[k];
   }
  }
 }
}

extern "C" G4_API void *g4_loss_create(const int32_t*, const double*, const double*) {
 error("SIGNED_LOSS_BACKEND_REQUIRES_EXPLICIT_SIGNED_FACTORY");
 return NULL;
}

extern "C" G4_API void *g4_loss_create_signed(const int32_t *n, const double *ax, const double *P, double regularization_rad_s) {
 error_text[0] = 0;
 if (!n || !ax || !P || !isfinite(regularization_rad_s) || regularization_rad_s <= 0.0) {
  error("INVALID_SIGNED_LOSS_GRID_INPUT");
  return NULL;
 }
 size_t count = 3;
 for (int j = 0; j < 4; j++) {
  if (n[j] < 2 || n[j] > 64) { error("SIGNED_LOSS_AXES_NEED_TWO_OR_MORE_SAMPLES"); return NULL; }
  count *= (size_t)n[j];
  if (count > 4194304) { error("LOSS_GRID_TOO_LARGE"); return NULL; }
 }
 if (!finite_array(P, (int)count)) { error("NONFINITE_LOSS_GRID"); return NULL; }
 for (size_t i = 0; i < count; i++) {
  if (P[i] < 0.0) { error("NONPASSIVE_NEGATIVE_LOSS"); return NULL; }
 }
 LossGrid *g = (LossGrid*)calloc(1, sizeof(LossGrid));
 if (!g) { error("ALLOCATION_FAILURE"); return NULL; }
 g->reg = regularization_rad_s;
 g->iq_zero = -1;
 int k = 0;
 for (int j = 0; j < 4; j++) {
  g->n[j] = n[j];
  for (int i = 0; i < n[j]; i++) {
   double v = ax[k++];
   if (!isfinite(v) || (i && v <= g->ax[j][i-1])) {
    free(g); error("ORDERED_FINITE_LOSS_AXES_REQUIRED"); return NULL;
   }
   g->ax[j][i] = v;
   if (j == 2 && fabs(v) < 1e-12) g->iq_zero = i;
  }
 }
 while (g->negative < n[3] && g->ax[3][g->negative] < 0.0) g->negative++;
 int nc = g->negative;
 if (nc < 2 || n[3] - nc < 2 || -g->ax[3][nc-1] <= g->reg || g->ax[3][nc] <= g->reg) {
  free(g);
  error("NEED_TWO_NONZERO_SPEED_LEVELS_PER_DIRECTION_ABOVE_REGULARIZATION");
  return NULL;
 }

 size_t n_fibers = (size_t)n[0] * (size_t)n[1] * (size_t)n[2];
 g->value = (double*)malloc(count * sizeof(double));
 g->log_w_val = (double*)calloc(count, sizeof(double));
 g->log_w_slope = (double*)calloc(count, sizeof(double));
 g->log_w_ok = (unsigned char*)calloc(n_fibers * 2 * 3, sizeof(unsigned char));
 if (!g->value || !g->log_w_val || !g->log_w_slope || !g->log_w_ok) {
  free(g->value); free(g->log_w_val); free(g->log_w_slope); free(g->log_w_ok); free(g);
  error("ALLOCATION_FAILURE");
  return NULL;
 }
 memcpy(g->value, P, count * sizeof(double));

 double lw_neg[64], lw_pos[64];
 int n_neg = nc, n_pos = n[3] - nc;
 for (int i = 0; i < n_neg; i++) lw_neg[i] = log(-g->ax[3][nc - 1 - i]);
 for (int i = 0; i < n_pos; i++) lw_pos[i] = log(g->ax[3][nc + i]);

 for (int it = 0; it < n[0]; it++) {
  for (int id = 0; id < n[1]; id++) {
   for (int iq = 0; iq < n[2]; iq++) {
    for (int s = 0; s < 2; s++) {
     int m = s ? n_pos : n_neg;
     const double *lx = s ? lw_pos : lw_neg;
     for (int comp = 0; comp < 3; comp++) {
      double ly[64], sl[64];
      int ok = 1;
      for (int i = 0; i < m; i++) {
       int ridx = s ? (nc + i) : (nc - 1 - i);
       double pv = g->value[signed_offset(g, it, id, iq, ridx) + comp];
       if (pv <= 0.0) { ok = 0; break; }
       ly[i] = log(pv);
      }
      g->log_w_ok[fiber_flag_offset(g, it, id, iq, s, comp)] = (unsigned char)ok;
      if (ok) {
       pchip_slopes(m, lx, ly, sl);
       for (int i = 0; i < m; i++) {
        int ridx = s ? (nc + i) : (nc - 1 - i);
        size_t off = signed_offset(g, it, id, iq, ridx) + comp;
        g->log_w_val[off] = ly[i];
        g->log_w_slope[off] = sl[i];
       }
      }
     }
    }
   }
  }
 }
 return g;
}

extern "C" G4_API void g4_loss_destroy(void *p) {
 if (p) {
  LossGrid *g = (LossGrid*)p;
  free(g->value);
  free(g->log_w_val);
  free(g->log_w_slope);
  free(g->log_w_ok);
  free(g);
 }
}

static int loss_eval(const LossGrid *g, const double *x, double *out) {
 if (!g || !finite_array(x, 4)) return error("NONFINITE_LOSS_STATE");
 int nc = g->negative;
 double w = fabs(x[3]);
 for (int j = 0; j < 4; j++) {
  if (x[j] < g->ax[j][0] || x[j] > g->ax[j][g->n[j]-1]) {
   snprintf(error_text, sizeof(error_text), "SIGNED_LOSS_DOMAIN_AXIS_%d: %.17g not in [%.17g,%.17g]",
            j, x[j], g->ax[j][0], g->ax[j][g->n[j]-1]);
   return 1;
  }
 }
 out[0] = out[1] = out[2] = out[3] = 0.0;
 if (w == 0.0) return 0;

 /* Id bracketing (linear) */
 int id_lo = 0;
 while (id_lo < g->n[1] - 2 && x[1] >= g->ax[1][id_lo+1]) id_lo++;
 double f_id = (x[1] - g->ax[1][id_lo]) / (g->ax[1][id_lo+1] - g->ax[1][id_lo]);
 double w_id0 = 1.0 - f_id, w_id1 = f_id;

 /* Temperature exact local PCHIP window (<= 4 nodes, 1 node on exact T grid) */
 int ts0 = 0, ts1 = 0;
 pchip_local_window(g->n[0], g->ax[0], x[0], &ts0, &ts1);
 int mt = ts1 - ts0 + 1;

 /* Signed speed index */
 int positive = x[3] > 0.0;
 int i0 = positive ? nc : nc - 1;
 double w0 = fabs(g->ax[3][i0]);
 int speed = positive ? nc : 0;
 double f_speed = 0.0;
 double log_w = (w >= w0) ? log(w) : 0.0;
 if (w >= w0) {
  int last = positive ? g->n[3] - 1 : nc - 1;
  while (speed < last - 1 && x[3] >= g->ax[3][speed+1]) speed++;
  f_speed = (x[3] - g->ax[3][speed]) / (g->ax[3][speed+1] - g->ax[3][speed]);
 }

 /* Active Iq half-axis (split at Iq=0) + exact local PCHIP window (<= 4 nodes) */
 int q_start = 0, q_end = g->n[2] - 1;
 if (g->iq_zero > 0 && g->iq_zero < g->n[2] - 1) {
  if (x[2] >= 0.0) { q_start = g->iq_zero; }
  else { q_end = g->iq_zero; }
 }
 int mq_half = q_end - q_start + 1;
 int qs0_rel = 0, qs1_rel = 0;
 pchip_local_window(mq_half, g->ax[2] + q_start, x[2], &qs0_rel, &qs1_rel);
 int mq = qs1_rel - qs0_rel + 1;

 double xq[4], yq[3][4];
 double yt[3][4];
 const double *xt = g->ax[0] + ts0;

 for (int qi = 0; qi < mq; qi++) {
  int iq = q_start + qs0_rel + qi;
  xq[qi] = g->ax[2][iq];
  for (int ti = 0; ti < mt; ti++) {
   int it = ts0 + ti;
   double v0[3], v1[3];
   speed_fiber_eval(g, it, id_lo,   iq, positive, x[3], w, log_w, speed, f_speed, v0);
   speed_fiber_eval(g, it, id_lo+1, iq, positive, x[3], w, log_w, speed, f_speed, v1);
   for (int c = 0; c < 3; c++) {
    yt[c][ti] = w_id0*v0[c] + w_id1*v1[c];
   }
  }
  for (int c = 0; c < 3; c++) {
   yq[c][qi] = (mt == 1) ? yt[c][0] : pchip_1d_eval(mt, xt, yt[c], x[0]);
  }
 }

 for (int c = 0; c < 3; c++) {
  double val = (mq == 1) ? yq[c][0] : pchip_1d_eval(mq, xq, yq[c], x[2]);
  out[c] = val < 0.0 ? 0.0 : val;
 }
 out[3] = (out[0] + out[1] + out[2]) / x[3];
 return finite_array(out, 4) ? 0 : error("NONFINITE_LOSS_RESULT");
}

extern "C" G4_API int g4_loss_evaluate(const void *g, const double *x, double *out) {
 error_text[0] = 0;
 return loss_eval((const LossGrid*)g, x, out);
}
