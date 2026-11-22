// 열린(편도) 기준 경로. 복도 직선 편도 trial이라 루프 경로(path.py의 LoopPath)를 쓸 수 없다.
// 끝을 넘어가면 마지막 점에 붙여 두고, 정지 판정은 이 s가 아니라 /trial/distance(오도메트리)로 한다.
// 열화 구간과 정지를 localization과 독립적으로 판정한다는 설계(docs/experiment_design.md 6.1)를 깨지 않기 위해서다.
#ifndef CONF_SPEED_MPC_REF_PATH_H
#define CONF_SPEED_MPC_REF_PATH_H

#include <cstddef>
#include <string>
#include <vector>

namespace conf_speed {
namespace mpc {

struct PathPoint {
  double x;
  double y;
  double yaw;
  double s;
  double curvature;
};

// 경로 기준 오차 좌표. MPC 상태가 그대로 이 값들이다.
struct PathError {
  double e_y;        // 횡오차(m). 진행 방향 왼쪽이 +
  double e_psi;      // 방위 오차(rad)
  double s;          // 경로 진행 거리(m). 기록용
  double curvature;  // 가장 가까운 점의 곡률(1/m). 직선 코스는 0
  std::size_t index;
};

class RefPath {
 public:
  // course_straight.csv(x,y,yaw,s,curvature) 읽기. 헤더 한 줄을 건너뛴다.
  // 형식이 틀리면 조용히 넘기지 않고 예외를 낸다. 경로가 틀린 채로 주행하면 위험하다.
  static RefPath loadCsv(const std::string& file);

  std::size_t size() const { return points_.size(); }
  double length() const { return points_.empty() ? 0.0 : points_.back().s; }
  const PathPoint& at(std::size_t i) const { return points_[i]; }

  // hint 주변 window 안에서만 찾는다. 전역 탐색은 처음 한 번(hint < 0)만 한다.
  // 복도 직선은 자기 자신과 닮은 구간이 없지만, 매 주기 408점을 다 보는 것은 낭비다.
  std::size_t nearest(double x, double y, long hint, std::size_t window) const;

  // 가장 가까운 두 점 사이를 선형 보간해 오차 좌표를 만든다.
  PathError error(double x, double y, double yaw, std::size_t index) const;

  // 끝에서 horizon만큼 앞을 볼 때 쓰는 곡률. 직선이라 상수지만 구조는 남긴다.
  double curvatureAt(double s) const;

 private:
  std::vector<PathPoint> points_;
};

// (-pi, pi]로 정규화
double normalizeAngle(double angle);

}  // namespace mpc
}  // namespace conf_speed

#endif
