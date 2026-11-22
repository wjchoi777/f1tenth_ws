// 선형 MPC 핵심부. ROS에 의존하지 않아서 단위 테스트에서 그대로 쓴다.
//
// 모델: kinematic bicycle(뒷바퀴 축 기준)을 기준 경로 주위에서 선형화한 오차 좌표 모델.
//   상태 x = [e_y, e_psi, v], 입력 u = [delta, a]
// 동결 문서(docs/experiment_design.md 1.3)의 [x, y, yaw, v] / [delta, a]와 같은 모델이다.
// 전역 좌표 대신 경로 오차 좌표로 쓴 것뿐이고, 변환은 다음과 같다.
//   e_y   = 경로 기준 횡오차(왼쪽 +),  e_psi = yaw - yaw_path
// 직선 경로(곡률 0)에서는 두 표현이 정확히 같은 식이 되고, 곡률 항은 아래 affine 항에 남겼다.
// 오차 좌표를 쓰는 이유는 QP 변수가 3개로 줄고(전역 좌표는 경로 추종 비용이 비선형) 기준점이
// 항상 원점이어서 선형화 오차가 작기 때문이다.
#ifndef CONF_SPEED_MPC_MPC_CORE_H
#define CONF_SPEED_MPC_MPC_CORE_H

#include <cstddef>
#include <string>
#include <vector>

#include <osqp.h>

namespace conf_speed {
namespace mpc {

// 모든 숫자는 config yaml에서 온다(AGENTS.md). 기본값은 두지 않고 노드가 반드시 채운다.
struct MpcConfig {
  int horizon;   // N
  double dt;     // s
  double wheelbase;

  // 비용 가중치
  double q_y;
  double q_psi;
  double q_v;
  double r_delta;
  double r_ddelta;  // 조향 변화량
  double r_a;
  double r_da;  // 가속 변화량
  double q_y_terminal;
  double q_psi_terminal;
  double q_v_terminal;

  // 하드 제약
  double max_steering;      // rad
  double max_steering_rate; // rad/s
  double a_min;             // m/s^2 (음수)
  double a_max;             // m/s^2
  double v_max;             // m/s

  // 소프트 제약(횡오차). e_y_limit는 노드가 복도 반폭에서 계산해 넣는다.
  double e_y_limit;
  double w_slack_quad;
  double w_slack_lin;

  // 선형화 기준 속도의 하한. 0에서 선형화하면 조향 입력이 모델에서 사라져(B 행렬이 0) QP가
  // 조향을 결정할 수 없다. 정지 상태에서 출발할 때도 QP가 풀리도록 하한을 둔다.
  double v_lin_min;

  // 솔버
  int max_iter;
  double eps_abs;
  double eps_rel;
  double time_limit;  // s, 0이면 제한 없음
  bool warm_start;
  bool polish;
};

struct MpcInput {
  double e_y;
  double e_psi;
  double v;
  double curvature;
  double v_ref;       // 이번 주기 목표 속도
  double delta_prev;  // 지난 주기에 실제로 낸 조향(변화율 제약과 변화량 비용의 기준)
  double a_prev;
};

struct MpcResult {
  // 기본값을 "풀리지 않았다"로 둔다. solve()가 예외로 빠져나가도 호출한 쪽이 초기화되지 않은
  // 값을 기록하거나 서보로 보내지 않도록 하기 위함이다.
  MpcResult()
      : solved(false),
        status_val(0),
        iterations(0),
        solve_time_ms(0.0),
        delta(0.0),
        accel(0.0),
        v_next(0.0),
        slack_used(false),
        slack_max(0.0) {}

  bool solved;
  int status_val;     // OSQP status_val
  int iterations;
  double solve_time_ms;
  // u_0, a_0, x_1의 v. 셋 다 하드 제약 안으로 자른 값이다(OSQP는 허용오차만큼 넘긴 해를
  // 돌려줄 수 있다. mpc_core.cpp 참고). pred_* 는 자르지 않은 QP 해 그대로다.
  double delta;
  double accel;
  double v_next;
  bool slack_used;
  double slack_max;
  std::vector<double> pred_e_y;
  std::vector<double> pred_e_psi;
  std::vector<double> pred_v;
  std::vector<double> pred_delta;
  std::vector<double> pred_a;
};

class LinearMpc {
 public:
  explicit LinearMpc(const MpcConfig& cfg);
  ~LinearMpc();

  // 설정이 모순되면 생성 시점에 예외를 낸다. 주행 중에 알면 늦다.
  static void validate(const MpcConfig& cfg);

  MpcResult solve(const MpcInput& in);

  const MpcConfig& config() const { return cfg_; }

  // 테스트와 기록용. 한 단계 이산 모델을 그대로 꺼낸다.
  // A = [[1, v dt, 0], [0, 1, 0], [0, 0, 1]]
  // B = [[v^2 dt^2 / (2L), 0], [v dt / L, 0], [0, dt]]
  // d = [-k v^2 dt^2 / 2, -k v dt, 0]
  static void discreteModel(double v_lin, double curvature, const MpcConfig& cfg,
                            double A[3][3], double B[3][2], double d[3]);

 private:
  LinearMpc(const LinearMpc&);
  LinearMpc& operator=(const LinearMpc&);

  int nx() const { return 3; }
  int nu() const { return 2; }
  int ix(int k) const { return 3 * k; }
  int iu(int k) const { return 3 * (cfg_.horizon + 1) + 2 * k; }
  int ie(int k) const { return 3 * (cfg_.horizon + 1) + 2 * cfg_.horizon + k; }

  // 매 주기 선형화 기준 속도(단계별). 현재 속도에서 가속 한계로 v_ref까지 올라가는 경로를 쓴다.
  // 한 값(v_ref)으로만 선형화하면 정지에서 출발할 때 초기 몇 단계의 모델이 과하게 빠르다.
  void linearizationSpeeds(const MpcInput& in, std::vector<double>* v_lin) const;

  void buildCost(const MpcInput& in, const std::vector<double>& v_lin);
  void buildConstraints(const MpcInput& in, const std::vector<double>& v_lin);

  MpcConfig cfg_;
  int nz_;
  int nc_;

  // 희소 패턴은 매 주기 같다(v_lin_min 하한 때문에 A, B의 0이 아닌 자리가 사라지지 않는다).
  // 그래서 setup은 한 번만 하고 값만 갱신한다. Jetson에서 매 주기 setup을 하면 느리다.
  std::vector<c_float> P_x_;
  std::vector<c_int> P_i_;
  std::vector<c_int> P_p_;
  std::vector<c_float> q_;
  std::vector<c_float> A_x_;
  std::vector<c_int> A_i_;
  std::vector<c_int> A_p_;
  std::vector<c_float> l_;
  std::vector<c_float> u_;

  csc* P_csc_;
  csc* A_csc_;
  OSQPData data_;
  OSQPSettings settings_;
  OSQPWorkspace* work_;
  bool setup_done_;
};

}  // namespace mpc
}  // namespace conf_speed

#endif
