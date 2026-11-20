#include "mpc_core.h"

#include <algorithm>
#include <cmath>
#include <map>
#include <sstream>
#include <stdexcept>

namespace conf_speed {
namespace mpc {
namespace {

const double kInf = OSQP_INFTY;

// (열, 행) 순서 map을 CSC로 바꾼다. 같은 자리에 여러 번 더해지는 항(대각 가중치 등)을 합쳐 준다.
// map을 쓰는 이유는 매 주기 같은 순서로 같은 패턴이 나와야 osqp_update_P/A로 값만 바꿀 수 있기 때문이다.
void toCsc(const std::map<std::pair<int, int>, double>& triplets, int rows, int cols,
           std::vector<c_float>* x, std::vector<c_int>* i, std::vector<c_int>* p) {
  (void)rows;
  x->clear();
  i->clear();
  p->assign(cols + 1, 0);
  int col = 0;
  for (std::map<std::pair<int, int>, double>::const_iterator it = triplets.begin();
       it != triplets.end(); ++it) {
    while (col < it->first.first) {
      ++col;
      (*p)[col] = static_cast<c_int>(x->size());
    }
    x->push_back(it->second);
    i->push_back(it->first.second);
  }
  while (col < cols) {
    ++col;
    (*p)[col] = static_cast<c_int>(x->size());
  }
}

// 패턴이 같은지 확인한다. 같지 않으면 osqp_update_* 가 틀린 값을 쓰게 되므로 바로 멈춘다.
bool samePattern(const std::vector<c_int>& a, const std::vector<c_int>& b) {
  return a.size() == b.size() && std::equal(a.begin(), a.end(), b.begin());
}

}  // namespace

void LinearMpc::validate(const MpcConfig& cfg) {
  std::ostringstream e;
  if (cfg.horizon < 2) e << "horizon이 2보다 작다; ";
  if (cfg.dt <= 0.0) e << "dt가 0 이하다; ";
  if (cfg.wheelbase <= 0.0) e << "wheelbase가 0 이하다; ";
  if (cfg.max_steering <= 0.0) e << "max_steering이 0 이하다; ";
  if (cfg.max_steering_rate <= 0.0) e << "max_steering_rate가 0 이하다; ";
  if (cfg.a_min >= 0.0) e << "a_min은 음수여야 한다; ";
  if (cfg.a_max <= 0.0) e << "a_max는 양수여야 한다; ";
  if (cfg.v_max <= 0.0) e << "v_max가 0 이하다; ";
  if (cfg.v_lin_min <= 0.0) e << "v_lin_min은 0보다 커야 한다(0이면 조향이 모델에서 사라진다); ";
  if (cfg.e_y_limit <= 0.0) e << "e_y_limit이 0 이하다(복도 반폭 - 차 반폭 - 여유); ";
  if (cfg.q_y < 0.0 || cfg.q_psi < 0.0 || cfg.q_v < 0.0) e << "상태 가중치가 음수다; ";
  if (cfg.r_delta <= 0.0 || cfg.r_a <= 0.0) e << "입력 가중치 r_delta, r_a는 0보다 커야 한다(QP가 볼록해야 한다); ";
  if (cfg.r_ddelta < 0.0 || cfg.r_da < 0.0) e << "변화량 가중치가 음수다; ";
  if (cfg.w_slack_quad <= 0.0 || cfg.w_slack_lin < 0.0) e << "slack 페널티가 잘못됐다; ";
  if (cfg.max_iter < 1) e << "max_iter가 1보다 작다; ";
  const std::string msg = e.str();
  if (!msg.empty()) throw std::runtime_error("mpc 설정 오류: " + msg);
}

void LinearMpc::discreteModel(double v_lin, double curvature, const MpcConfig& cfg,
                              double A[3][3], double B[3][2], double d[3]) {
  const double dt = cfg.dt;
  const double L = cfg.wheelbase;
  // 연속 모델 A_c는 (0,1) 한 자리만 v_lin이라 A_c^2 = 0이다. 그래서 exp(A_c dt) = I + A_c dt이고
  // B의 적분도 (I dt + A_c dt^2/2) B_c로 정확히 떨어진다. 전진 오일러로 하면 e_y가 조향에
  // 한 단계 늦게 반응해(B의 첫 행이 0) N이 짧을 때 조향이 과하게 나온다.
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) A[i][j] = (i == j) ? 1.0 : 0.0;
    for (int j = 0; j < 2; ++j) B[i][j] = 0.0;
    d[i] = 0.0;
  }
  A[0][1] = v_lin * dt;

  B[0][0] = v_lin * v_lin * dt * dt / (2.0 * L);
  B[1][0] = v_lin * dt / L;
  B[2][1] = dt;

  // 곡률 항은 상태와 무관한 affine 항이다. 직선 코스는 curvature = 0이라 0이 된다.
  d[0] = -curvature * v_lin * v_lin * dt * dt / 2.0;
  d[1] = -curvature * v_lin * dt;
}

LinearMpc::LinearMpc(const MpcConfig& cfg)
    : cfg_(cfg), P_csc_(NULL), A_csc_(NULL), work_(NULL), setup_done_(false) {
  validate(cfg_);
  const int N = cfg_.horizon;
  nz_ = 3 * (N + 1) + 2 * N + (N + 1);
  // 초기조건 3, 동역학 3N, v 범위 N+1, 입력 범위 2N, 조향 변화율 N, 소프트 e_y 2(N+1), slack >= 0 N+1
  nc_ = 3 + 3 * N + (N + 1) + 2 * N + N + 2 * (N + 1) + (N + 1);

  osqp_set_default_settings(&settings_);
  settings_.verbose = 0;
  settings_.max_iter = cfg_.max_iter;
  settings_.eps_abs = cfg_.eps_abs;
  settings_.eps_rel = cfg_.eps_rel;
  settings_.warm_start = cfg_.warm_start ? 1 : 0;
  settings_.polish = cfg_.polish ? 1 : 0;
#ifdef PROFILING
  settings_.time_limit = cfg_.time_limit;
#endif
}

LinearMpc::~LinearMpc() {
  if (work_) osqp_cleanup(work_);
  if (P_csc_) c_free(P_csc_);
  if (A_csc_) c_free(A_csc_);
}

void LinearMpc::linearizationSpeeds(const MpcInput& in, std::vector<double>* v_lin) const {
  const int N = cfg_.horizon;
  v_lin->assign(N + 1, cfg_.v_lin_min);
  double v = in.v;
  for (int k = 0; k <= N; ++k) {
    // 하한을 두는 이유: v=0에서 선형화하면 B가 0이 되어 조향이 결정되지 않는다(mpc_core.h 참고).
    (*v_lin)[k] = std::max(cfg_.v_lin_min, std::min(cfg_.v_max, v));
    const double dv = in.v_ref - v;
    const double step = (dv >= 0.0 ? cfg_.a_max : cfg_.a_min) * cfg_.dt;
    v = (std::fabs(dv) < std::fabs(step)) ? in.v_ref : v + step;
    if (v < 0.0) v = 0.0;
  }
}

void LinearMpc::buildCost(const MpcInput& in, const std::vector<double>& v_lin) {
  (void)v_lin;
  const int N = cfg_.horizon;
  std::map<std::pair<int, int>, double> P;  // key = (col, row), 상삼각만
  q_.assign(nz_, 0.0);

  // w * (z - r)^2  ->  P[z][z] += 2w, q[z] += -2wr   (OSQP는 0.5 z'Pz + q'z를 최소화한다)
  for (int k = 0; k <= N; ++k) {
    const bool terminal = (k == N);
    const double wy = terminal ? cfg_.q_y_terminal : cfg_.q_y;
    const double wpsi = terminal ? cfg_.q_psi_terminal : cfg_.q_psi;
    const double wv = terminal ? cfg_.q_v_terminal : cfg_.q_v;
    const int iy = ix(k);
    P[std::make_pair(iy + 0, iy + 0)] += 2.0 * wy;
    P[std::make_pair(iy + 1, iy + 1)] += 2.0 * wpsi;
    P[std::make_pair(iy + 2, iy + 2)] += 2.0 * wv;
    q_[iy + 2] += -2.0 * wv * in.v_ref;

    // slack: 2차 + 1차 페널티를 같이 둔다. 1차 항이 있으면 제약을 지킬 수 있는 상황에서 slack이
    // 정확히 0이 되고(exact penalty), 2차 항이 있으면 QP가 항상 유계가 된다.
    const int je = ie(k);
    P[std::make_pair(je, je)] += 2.0 * cfg_.w_slack_quad;
    q_[je] += cfg_.w_slack_lin;
  }

  for (int k = 0; k < N; ++k) {
    const int ju = iu(k);
    P[std::make_pair(ju + 0, ju + 0)] += 2.0 * cfg_.r_delta;
    P[std::make_pair(ju + 1, ju + 1)] += 2.0 * cfg_.r_a;

    // 변화량 비용: (u_k - u_{k-1})^2. k=0의 기준은 지난 주기에 실제로 낸 입력이다.
    // 이 항이 없으면 조향 명령이 주기마다 튀어 서보와 타이어가 떨린다.
    if (k == 0) {
      P[std::make_pair(ju + 0, ju + 0)] += 2.0 * cfg_.r_ddelta;
      q_[ju + 0] += -2.0 * cfg_.r_ddelta * in.delta_prev;
      P[std::make_pair(ju + 1, ju + 1)] += 2.0 * cfg_.r_da;
      q_[ju + 1] += -2.0 * cfg_.r_da * in.a_prev;
    } else {
      const int jp = iu(k - 1);
      P[std::make_pair(ju + 0, ju + 0)] += 2.0 * cfg_.r_ddelta;
      P[std::make_pair(jp + 0, jp + 0)] += 2.0 * cfg_.r_ddelta;
      P[std::make_pair(ju + 0, jp + 0)] += -2.0 * cfg_.r_ddelta;  // 상삼각(행 < 열)
      P[std::make_pair(ju + 1, ju + 1)] += 2.0 * cfg_.r_da;
      P[std::make_pair(jp + 1, jp + 1)] += 2.0 * cfg_.r_da;
      P[std::make_pair(ju + 1, jp + 1)] += -2.0 * cfg_.r_da;
    }
  }

  std::vector<c_int> P_i_new;
  std::vector<c_int> P_p_new;
  std::vector<c_float> P_x_new;
  toCsc(P, nz_, nz_, &P_x_new, &P_i_new, &P_p_new);
  if (setup_done_ && !(samePattern(P_i_, P_i_new) && samePattern(P_p_, P_p_new))) {
    throw std::runtime_error("mpc: P 희소 패턴이 주기마다 달라졌다");
  }
  P_x_.swap(P_x_new);
  P_i_.swap(P_i_new);
  P_p_.swap(P_p_new);
}

void LinearMpc::buildConstraints(const MpcInput& in, const std::vector<double>& v_lin) {
  const int N = cfg_.horizon;
  std::map<std::pair<int, int>, double> A;  // key = (col, row)
  l_.assign(nc_, -kInf);
  u_.assign(nc_, kInf);
  int row = 0;

  // 1) 초기 조건 x_0 = 측정 상태
  const double x0[3] = {in.e_y, in.e_psi, in.v};
  for (int i = 0; i < 3; ++i) {
    A[std::make_pair(ix(0) + i, row)] += 1.0;
    l_[row] = x0[i];
    u_[row] = x0[i];
    ++row;
  }

  // 2) 동역학 x_{k+1} - A x_k - B u_k = d
  for (int k = 0; k < N; ++k) {
    double Ad[3][3];
    double Bd[3][2];
    double dd[3];
    discreteModel(v_lin[k], in.curvature, cfg_, Ad, Bd, dd);
    for (int i = 0; i < 3; ++i) {
      A[std::make_pair(ix(k + 1) + i, row)] += 1.0;
      for (int j = 0; j < 3; ++j) {
        // 0이어도 자리를 남겨 희소 패턴을 고정한다. 그래야 osqp_update_A로 값만 바꿀 수 있다.
        A[std::make_pair(ix(k) + j, row)] += -Ad[i][j];
      }
      for (int j = 0; j < 2; ++j) {
        A[std::make_pair(iu(k) + j, row)] += -Bd[i][j];
      }
      l_[row] = dd[i];
      u_[row] = dd[i];
      ++row;
    }
  }

  // 3) 속도 범위 0 <= v <= v_max. 하한 0은 후진 금지이자 "정지 명령은 0을 허용"의 근거다.
  for (int k = 0; k <= N; ++k) {
    A[std::make_pair(ix(k) + 2, row)] += 1.0;
    l_[row] = 0.0;
    u_[row] = cfg_.v_max;
    ++row;
  }

  // 4) 입력 범위
  for (int k = 0; k < N; ++k) {
    A[std::make_pair(iu(k) + 0, row)] += 1.0;
    l_[row] = -cfg_.max_steering;
    u_[row] = cfg_.max_steering;
    ++row;
    A[std::make_pair(iu(k) + 1, row)] += 1.0;
    l_[row] = cfg_.a_min;
    u_[row] = cfg_.a_max;
    ++row;
  }

  // 5) 조향 변화율. 서보가 따라올 수 있는 범위로 묶는다. k=0은 지난 주기 명령이 기준이다.
  const double dmax = cfg_.max_steering_rate * cfg_.dt;
  for (int k = 0; k < N; ++k) {
    A[std::make_pair(iu(k) + 0, row)] += 1.0;
    if (k == 0) {
      l_[row] = in.delta_prev - dmax;
      u_[row] = in.delta_prev + dmax;
    } else {
      A[std::make_pair(iu(k - 1) + 0, row)] += -1.0;
      l_[row] = -dmax;
      u_[row] = dmax;
    }
    ++row;
  }

  // 6) 소프트 횡오차: |e_y| <= e_y_limit + eps. 벽에 붙는 것은 막되, 못 지킬 상황에서 QP가
  //    실패해 정지해 버리는 것보다 큰 페널티를 물고 계속 푸는 쪽이 안전하다.
  for (int k = 0; k <= N; ++k) {
    A[std::make_pair(ix(k) + 0, row)] += 1.0;
    A[std::make_pair(ie(k), row)] += -1.0;
    u_[row] = cfg_.e_y_limit;
    ++row;
    A[std::make_pair(ix(k) + 0, row)] += -1.0;
    A[std::make_pair(ie(k), row)] += -1.0;
    u_[row] = cfg_.e_y_limit;
    ++row;
  }

  // 7) slack >= 0
  for (int k = 0; k <= N; ++k) {
    A[std::make_pair(ie(k), row)] += 1.0;
    l_[row] = 0.0;
    u_[row] = kInf;
    ++row;
  }

  if (row != nc_) {
    std::ostringstream msg;
    msg << "mpc: 제약 행 수가 맞지 않는다 (" << row << " != " << nc_ << ")";
    throw std::runtime_error(msg.str());
  }

  std::vector<c_int> A_i_new;
  std::vector<c_int> A_p_new;
  std::vector<c_float> A_x_new;
  toCsc(A, nc_, nz_, &A_x_new, &A_i_new, &A_p_new);
  if (setup_done_ && !(samePattern(A_i_, A_i_new) && samePattern(A_p_, A_p_new))) {
    throw std::runtime_error("mpc: A 희소 패턴이 주기마다 달라졌다");
  }
  A_x_.swap(A_x_new);
  A_i_.swap(A_i_new);
  A_p_.swap(A_p_new);
}

MpcResult LinearMpc::solve(const MpcInput& in) {
  const int N = cfg_.horizon;
  std::vector<double> v_lin;
  linearizationSpeeds(in, &v_lin);
  buildCost(in, v_lin);
  buildConstraints(in, v_lin);

  MpcResult out;  // 기본값은 "풀리지 않았다"

  if (!setup_done_) {
    P_csc_ = csc_matrix(nz_, nz_, static_cast<c_int>(P_x_.size()), P_x_.data(), P_i_.data(),
                        P_p_.data());
    A_csc_ = csc_matrix(nc_, nz_, static_cast<c_int>(A_x_.size()), A_x_.data(), A_i_.data(),
                        A_p_.data());
    data_.n = nz_;
    data_.m = nc_;
    data_.P = P_csc_;
    data_.A = A_csc_;
    data_.q = q_.data();
    data_.l = l_.data();
    data_.u = u_.data();
    if (osqp_setup(&work_, &data_, &settings_) != 0) {
      throw std::runtime_error("mpc: osqp_setup 실패");
    }
    setup_done_ = true;
  } else {
    // 패턴이 같으므로 값만 바꾼다. 매 주기 setup을 다시 하면 Jetson에서 주기를 못 맞춘다.
    osqp_update_P(work_, P_x_.data(), OSQP_NULL, static_cast<c_int>(P_x_.size()));
    osqp_update_A(work_, A_x_.data(), OSQP_NULL, static_cast<c_int>(A_x_.size()));
    osqp_update_lin_cost(work_, q_.data());
    osqp_update_bounds(work_, l_.data(), u_.data());
  }

  osqp_solve(work_);
  out.status_val = static_cast<int>(work_->info->status_val);
  out.iterations = static_cast<int>(work_->info->iter);
  out.solve_time_ms = static_cast<double>(work_->info->run_time) * 1000.0;
  // solved_inaccurate는 쓰지 않는다. 반복 한계나 시간 한계에 걸린 해를 그대로 서보에 보내지 않는다.
  out.solved = (out.status_val == OSQP_SOLVED);
  if (!out.solved) return out;

  const c_float* z = work_->solution->x;
  out.pred_e_y.resize(N + 1);
  out.pred_e_psi.resize(N + 1);
  out.pred_v.resize(N + 1);
  for (int k = 0; k <= N; ++k) {
    out.pred_e_y[k] = z[ix(k) + 0];
    out.pred_e_psi[k] = z[ix(k) + 1];
    out.pred_v[k] = z[ix(k) + 2];
    const double eps = z[ie(k)];
    if (eps > out.slack_max) out.slack_max = eps;
  }
  out.pred_delta.resize(N);
  out.pred_a.resize(N);
  for (int k = 0; k < N; ++k) {
    out.pred_delta[k] = z[iu(k) + 0];
    out.pred_a[k] = z[iu(k) + 1];
  }
  // OSQP는 수렴 허용오차(eps_abs)만큼 제약을 넘은 해를 "풀렸다"고 돌려준다. 실제로 조향
  // 0.21001rad(한계 0.21)이 나오는 것을 확인했다. 서보와 모터에 그대로 보내면 하드 제약이
  // 제약이 아니게 되므로, 여기서 한 번 잘라서 내보낸다. 자른 값만 기록에 남는다.
  const double dmax = cfg_.max_steering_rate * cfg_.dt;
  const double delta_lo = std::max(-cfg_.max_steering, in.delta_prev - dmax);
  const double delta_hi = std::min(cfg_.max_steering, in.delta_prev + dmax);
  out.delta = std::min(delta_hi, std::max(delta_lo, static_cast<double>(out.pred_delta[0])));
  out.accel = std::min(cfg_.a_max, std::max(cfg_.a_min, static_cast<double>(out.pred_a[0])));
  out.v_next = std::min(cfg_.v_max, std::max(0.0, static_cast<double>(out.pred_v[1])));
  // 수치 오차로 생기는 아주 작은 slack은 "썼다"고 보지 않는다. 기록이 의미를 잃는다.
  out.slack_used = out.slack_max > 1e-6;
  return out;
}

}  // namespace mpc
}  // namespace conf_speed
