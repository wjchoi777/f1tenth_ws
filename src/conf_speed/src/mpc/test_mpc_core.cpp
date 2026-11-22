// MPC 핵심부 단위 테스트. ROS 없이 돈다. 실차 합격 판정이 아니라 코드가 설계대로 동작하는지만 본다.
// 풀이 시간은 노트북 기준이라 참고용이다. 실차 기준(Jetson p99 < 15ms)은 docs/mpc_tuning.md에 있다.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <string>
#include <vector>

#include <unistd.h>

#include <gtest/gtest.h>

#include "mpc_core.h"
#include "ref_path.h"

using conf_speed::mpc::LinearMpc;
using conf_speed::mpc::MpcConfig;
using conf_speed::mpc::MpcInput;
using conf_speed::mpc::MpcResult;
using conf_speed::mpc::PathError;
using conf_speed::mpc::RefPath;

namespace {

// config/mpc.yaml의 초기값과 같게 맞춘다. 숫자가 갈라지면 테스트가 실차 설정을 못 지킨다.
MpcConfig defaultConfig() {
  MpcConfig c;
  c.horizon = 20;
  c.dt = 0.05;
  c.wheelbase = 0.33;
  c.q_y = 10.0;
  c.q_psi = 5.0;
  c.q_v = 1.0;
  c.r_delta = 1.0;
  c.r_ddelta = 20.0;
  c.r_a = 0.5;
  c.r_da = 2.0;
  c.q_y_terminal = 50.0;
  c.q_psi_terminal = 25.0;
  c.q_v_terminal = 1.0;
  c.max_steering = 0.21;
  c.max_steering_rate = 1.5;
  c.a_min = -2.0;
  c.a_max = 1.5;
  c.v_max = 2.0;
  c.e_y_limit = 1.0;
  c.w_slack_quad = 1000.0;
  c.w_slack_lin = 1000.0;
  c.v_lin_min = 0.3;
  c.max_iter = 4000;
  c.eps_abs = 1e-4;
  c.eps_rel = 1e-4;
  c.time_limit = 0.0;
  c.warm_start = true;
  c.polish = false;
  return c;
}

// 직선 경로 CSV를 임시 파일로 만든다. 실제 course_straight.csv와 같은 형식, 같은 간격(0.05m)이다.
std::string writeStraightCsv(double y0, double length, double spacing) {
  char tmpl[] = "/tmp/conf_speed_mpc_path_XXXXXX";
  const int fd = mkstemp(tmpl);
  if (fd >= 0) close(fd);
  std::ofstream out(tmpl);
  out << "x,y,yaw,s,curvature\n";
  for (double s = 0.0; s <= length + 1e-9; s += spacing) {
    out << s << "," << y0 << ",0.0," << s << ",0.0\n";
  }
  out.close();
  return std::string(tmpl);
}

// 비선형 kinematic bicycle 플랜트. MPC가 선형화한 모델이 아니라 원래 모델로 돌려야
// 선형화 오차까지 포함한 수렴을 본다.
struct Plant {
  double x, y, yaw, v;
  void step(double delta, double accel, double dt, double L) {
    x += v * std::cos(yaw) * dt;
    y += v * std::sin(yaw) * dt;
    yaw += v * std::tan(delta) / L * dt;
    v += accel * dt;
    if (v < 0.0) v = 0.0;
  }
};

struct RunLog {
  std::vector<double> e_y;
  std::vector<double> delta;
  std::vector<double> accel;
  std::vector<double> v;
  std::vector<double> solve_ms;
  int solve_fail;
  bool slack_ever;
  RunLog() : solve_fail(0), slack_ever(false) {}
};

// 닫힌 루프로 steps번 돌린다. 속도 명령은 노드와 같게 x_1의 v를 쓴다.
RunLog runClosedLoop(const MpcConfig& cfg, const RefPath& path, double e_y0, double e_psi0,
                     double v0, double v_ref, int steps) {
  LinearMpc mpc(cfg);
  Plant plant;
  plant.x = 0.0;
  plant.y = path.at(0).y + e_y0;
  plant.yaw = e_psi0;
  plant.v = v0;

  RunLog log;
  double delta_prev = 0.0;
  double a_prev = 0.0;
  long hint = -1;
  for (int i = 0; i < steps; ++i) {
    const std::size_t idx = path.nearest(plant.x, plant.y, hint, 40);
    hint = static_cast<long>(idx);
    const PathError err = path.error(plant.x, plant.y, plant.yaw, idx);

    MpcInput in;
    in.e_y = err.e_y;
    in.e_psi = err.e_psi;
    in.v = plant.v;
    in.curvature = err.curvature;
    in.v_ref = v_ref;
    in.delta_prev = delta_prev;
    in.a_prev = a_prev;

    const MpcResult r = mpc.solve(in);
    log.e_y.push_back(err.e_y);
    log.v.push_back(plant.v);
    log.solve_ms.push_back(r.solve_time_ms);
    if (!r.solved) {
      ++log.solve_fail;
      continue;
    }
    if (r.slack_used) log.slack_ever = true;
    log.delta.push_back(r.delta);
    log.accel.push_back(r.accel);
    plant.step(r.delta, r.accel, cfg.dt, cfg.wheelbase);
    delta_prev = r.delta;
    a_prev = r.accel;
  }
  return log;
}

double percentile(std::vector<double> v, double p) {
  if (v.empty()) return 0.0;
  std::sort(v.begin(), v.end());
  std::size_t i = static_cast<std::size_t>(p * (v.size() - 1) + 0.5);
  return v[i];
}

}  // namespace

// --- 이산 모델 ---

TEST(DiscreteModel, MatchesClosedForm) {
  MpcConfig cfg = defaultConfig();
  double A[3][3], B[3][2], d[3];
  const double v = 1.5;
  LinearMpc::discreteModel(v, 0.0, cfg, A, B, d);

  EXPECT_DOUBLE_EQ(1.0, A[0][0]);
  EXPECT_DOUBLE_EQ(v * cfg.dt, A[0][1]);
  EXPECT_DOUBLE_EQ(1.0, A[1][1]);
  EXPECT_DOUBLE_EQ(1.0, A[2][2]);
  // e_y가 조향에 한 단계 안에 반응해야 한다(전진 오일러면 0이 된다).
  EXPECT_DOUBLE_EQ(v * v * cfg.dt * cfg.dt / (2.0 * cfg.wheelbase), B[0][0]);
  EXPECT_GT(B[0][0], 0.0);
  EXPECT_DOUBLE_EQ(v * cfg.dt / cfg.wheelbase, B[1][0]);
  EXPECT_DOUBLE_EQ(cfg.dt, B[2][1]);
  EXPECT_DOUBLE_EQ(0.0, d[0]);
  EXPECT_DOUBLE_EQ(0.0, d[1]);
}

TEST(DiscreteModel, CurvatureEntersAffineTermOnly) {
  MpcConfig cfg = defaultConfig();
  double A0[3][3], B0[3][2], d0[3];
  double A1[3][3], B1[3][2], d1[3];
  LinearMpc::discreteModel(1.5, 0.0, cfg, A0, B0, d0);
  LinearMpc::discreteModel(1.5, 0.4, cfg, A1, B1, d1);
  for (int i = 0; i < 3; ++i) {
    for (int j = 0; j < 3; ++j) EXPECT_DOUBLE_EQ(A0[i][j], A1[i][j]);
    for (int j = 0; j < 2; ++j) EXPECT_DOUBLE_EQ(B0[i][j], B1[i][j]);
  }
  EXPECT_LT(d1[1], 0.0);
  EXPECT_DOUBLE_EQ(0.0, d1[2]);
}

// --- 설정 검증 ---

TEST(Validate, RejectsBadConfig) {
  MpcConfig cfg = defaultConfig();
  cfg.v_lin_min = 0.0;  // 0에서 선형화하면 조향이 모델에서 사라진다
  EXPECT_THROW(LinearMpc::validate(cfg), std::runtime_error);

  cfg = defaultConfig();
  cfg.a_max = -1.0;
  EXPECT_THROW(LinearMpc::validate(cfg), std::runtime_error);

  cfg = defaultConfig();
  cfg.r_delta = 0.0;  // QP가 볼록하지 않을 수 있다
  EXPECT_THROW(LinearMpc::validate(cfg), std::runtime_error);

  EXPECT_NO_THROW(LinearMpc::validate(defaultConfig()));
}

// --- 경로 ---

TEST(RefPathTest, StraightErrorCoordinates) {
  const std::string file = writeStraightCsv(-0.1374, 2.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  std::remove(file.c_str());

  ASSERT_GT(path.size(), 10u);
  // 왼쪽(+y)으로 벗어나면 e_y가 +다. course.yaml에서 +y가 진행 방향 왼쪽이다.
  const std::size_t idx = path.nearest(1.0, -0.1374 + 0.2, -1, 0);
  const PathError e = path.error(1.0, -0.1374 + 0.2, 0.1, idx);
  EXPECT_NEAR(0.2, e.e_y, 1e-6);
  EXPECT_NEAR(0.1, e.e_psi, 1e-6);
  EXPECT_NEAR(1.0, e.s, 0.03);
  EXPECT_DOUBLE_EQ(0.0, e.curvature);
}

TEST(RefPathTest, RejectsBrokenCsv) {
  char tmpl[] = "/tmp/conf_speed_mpc_bad_XXXXXX";
  const int fd = mkstemp(tmpl);
  if (fd >= 0) close(fd);
  std::ofstream out(tmpl);
  out << "x,y,yaw,s,curvature\n0.0,0.0,0.0\n";
  out.close();
  EXPECT_THROW(RefPath::loadCsv(tmpl), std::runtime_error);
  std::remove(tmpl);
}

#ifdef CONF_SPEED_CONFIG_DIR
TEST(RefPathTest, LoadsRealCourseCsv) {
  const RefPath path = RefPath::loadCsv(std::string(CONF_SPEED_CONFIG_DIR) +
                                        "/paths/course_straight.csv");
  // course.yaml straight_remapped: 정지 구간 끝 station 22.05m(맵 x 20.28), 직선이라 곡률 0.
  // 20.3은 출발 마커가 맵 원점이던 때의 값이다(2026-11-20에 마커를 맵 x -1.77로 옮겨 station이 +1.75됐다).
  EXPECT_NEAR(22.05, path.length(), 0.06);
  EXPECT_NEAR(0.0, path.at(path.size() / 2).curvature, 1e-9);
}
#endif

// --- 횡오차 수렴 (3.2 완료 기준) ---

TEST(ClosedLoop, LateralErrorConvergesOnStraight) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(-0.1374, 30.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);

  // 0.3m 벗어난 상태에서 출발. 복도 반폭 1.44m 안이라 소프트 제약은 안 걸린다.
  const RunLog log = runClosedLoop(cfg, path, 0.3, 0.0, 1.0, 1.5, 200);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  // 2초(40스텝) 안에 5cm 안으로 들어오고, 이후에는 1cm 안에 머문다.
  EXPECT_LT(std::fabs(log.e_y[40]), 0.05);
  for (std::size_t i = 100; i < log.e_y.size(); ++i) {
    EXPECT_LT(std::fabs(log.e_y[i]), 0.01) << "i=" << i;
  }
  EXPECT_FALSE(log.slack_ever);
}

TEST(ClosedLoop, ConvergesFromHeadingError) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(0.0, 30.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  // 조향 한계(0.21rad)보다 큰 방위 오차에서 출발한다.
  const RunLog log = runClosedLoop(cfg, path, 0.0, 0.25, 1.0, 1.5, 200);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  for (std::size_t i = 120; i < log.e_y.size(); ++i) {
    EXPECT_LT(std::fabs(log.e_y[i]), 0.02) << "i=" << i;
  }
}

TEST(ClosedLoop, TracksTargetSpeedFromStandstill) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(0.0, 40.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  // 정지에서 출발한다. v_lin_min이 없으면 이 경우에 조향이 결정되지 않는다.
  const RunLog log = runClosedLoop(cfg, path, 0.05, 0.0, 0.0, 1.8, 200);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  EXPECT_NEAR(1.8, log.v.back(), 0.05);
  EXPECT_LT(std::fabs(log.e_y.back()), 0.02);
}

TEST(ClosedLoop, StopCommandReachesZero) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(0.0, 30.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  // v_ref 0은 정지 명령이다. 최저 속도 제한은 노드가 주행 중에만 걸고 여기서는 걸지 않는다.
  const RunLog log = runClosedLoop(cfg, path, 0.0, 0.0, 2.0, 0.0, 100);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  // QP 해는 정확히 0이 아니라 수 mm/s가 남는다(수렴 허용오차와 가중치 균형). 그래서 정지 명령을
  // QP 값에 맡기지 않고, 노드가 정지·비상정지·disabled에서 0을 직접 낸다(mpc_node.cpp).
  EXPECT_LT(log.v.back(), 0.01);
}

// --- 제약 준수 ---

TEST(Constraints, HardLimitsAreRespected) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(0.0, 40.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  // 큰 횡오차 + 방위 오차 + 정지 출발. 제약이 가장 세게 걸리는 조건으로 돌린다.
  const RunLog log = runClosedLoop(cfg, path, 0.8, -0.3, 0.0, 2.0, 300);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  // MpcResult의 입력은 코어에서 하드 제약으로 잘라 내보내므로 여유를 두지 않고 본다.
  // 자르지 않으면 OSQP 허용오차만큼 넘은 값(실측 0.210011rad)이 서보로 간다.
  const double tol = 0.0;
  double prev = 0.0;
  for (std::size_t i = 0; i < log.delta.size(); ++i) {
    EXPECT_LE(std::fabs(log.delta[i]), cfg.max_steering + tol) << "i=" << i;
    EXPECT_LE(std::fabs(log.delta[i] - prev), cfg.max_steering_rate * cfg.dt + tol) << "i=" << i;
    prev = log.delta[i];
  }
  for (std::size_t i = 0; i < log.accel.size(); ++i) {
    EXPECT_GE(log.accel[i], cfg.a_min - tol) << "i=" << i;
    EXPECT_LE(log.accel[i], cfg.a_max + tol) << "i=" << i;
  }
  for (std::size_t i = 0; i < log.v.size(); ++i) {
    EXPECT_GE(log.v[i], -tol) << "i=" << i;
    EXPECT_LE(log.v[i], cfg.v_max + 0.01) << "i=" << i;
  }
}

TEST(Constraints, SteeringRateLimitBindsFromPreviousCommand) {
  MpcConfig cfg = defaultConfig();
  LinearMpc mpc(cfg);
  MpcInput in;
  in.e_y = 1.0;  // 한쪽으로 크게 벗어나 최대 조향을 원하는 상태
  in.e_psi = 0.0;
  in.v = 2.0;
  in.curvature = 0.0;
  in.v_ref = 2.0;
  in.delta_prev = 0.0;
  in.a_prev = 0.0;
  const MpcResult r = mpc.solve(in);
  ASSERT_TRUE(r.solved);
  // 한 주기 변화량은 1.5rad/s * 0.05s = 0.075rad을 넘을 수 없다.
  EXPECT_LE(std::fabs(r.delta - in.delta_prev), cfg.max_steering_rate * cfg.dt + 1e-5);
  EXPECT_LT(r.delta, 0.0);  // +e_y(왼쪽)면 오른쪽(-)으로 꺾어야 한다
}

TEST(Constraints, SoftLateralLimitUsesSlackInsteadOfFailing) {
  MpcConfig cfg = defaultConfig();
  LinearMpc mpc(cfg);
  MpcInput in;
  // 소프트 제약 한계를 이미 넘은 상태. 하드 제약이면 QP가 풀리지 않아 정지해 버린다.
  in.e_y = cfg.e_y_limit + 0.3;
  in.e_psi = 0.0;
  in.v = 1.5;
  in.curvature = 0.0;
  in.v_ref = 1.5;
  in.delta_prev = 0.0;
  in.a_prev = 0.0;
  const MpcResult r = mpc.solve(in);
  EXPECT_TRUE(r.solved);
  EXPECT_TRUE(r.slack_used);
  EXPECT_GT(r.slack_max, 0.1);
  EXPECT_LE(std::fabs(r.delta), cfg.max_steering + 1e-5);
}

// --- 풀이 시간 (노트북 기준, 참고용) ---

TEST(SolveTime, LaptopReference) {
  const MpcConfig cfg = defaultConfig();
  const std::string file = writeStraightCsv(0.0, 60.0, 0.05);
  const RefPath path = RefPath::loadCsv(file);
  const RunLog log = runClosedLoop(cfg, path, 0.4, 0.1, 0.0, 2.0, 400);
  std::remove(file.c_str());

  ASSERT_EQ(0, log.solve_fail);
  const double p50 = percentile(log.solve_ms, 0.50);
  const double p99 = percentile(log.solve_ms, 0.99);
  std::printf("[풀이 시간, 노트북 참고용] N=%d dt=%.3f n=%zu p50=%.3fms p99=%.3fms max=%.3fms\n",
              cfg.horizon, cfg.dt, log.solve_ms.size(), p50, p99,
              *std::max_element(log.solve_ms.begin(), log.solve_ms.end()));
  // 실차 기준(Jetson p99 < 15ms)이 아니다. 노트북에서 제어 주기 50ms를 넘으면 설계가 잘못된 것이라
  // 그 선만 막는다.
  EXPECT_LT(p99, 50.0);
}

// catkin_add_gtest는 gtest_main을 링크하지 않으므로 main을 직접 둔다.
int main(int argc, char** argv) {
  testing::InitGoogleTest(&argc, argv);
  return RUN_ALL_TESTS();
}
