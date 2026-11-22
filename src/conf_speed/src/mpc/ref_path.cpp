#include "ref_path.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace conf_speed {
namespace mpc {

double normalizeAngle(double angle) {
  while (angle > M_PI) angle -= 2.0 * M_PI;
  while (angle <= -M_PI) angle += 2.0 * M_PI;
  return angle;
}

RefPath RefPath::loadCsv(const std::string& file) {
  std::ifstream in(file.c_str());
  if (!in) throw std::runtime_error("경로 파일을 열 수 없다: " + file);

  RefPath path;
  std::string line;
  std::size_t lineno = 0;
  while (std::getline(in, line)) {
    ++lineno;
    if (!line.empty() && line[line.size() - 1] == '\r') line.erase(line.size() - 1);
    if (line.empty()) continue;
    // 헤더(x,y,yaw,s,curvature)는 숫자가 아니라 첫 글자로 걸러낸다.
    if (lineno == 1 && (line[0] == 'x' || line[0] == '#')) continue;

    std::istringstream ss(line);
    std::string cell;
    double value[5];
    int n = 0;
    while (n < 5 && std::getline(ss, cell, ',')) {
      char* end = NULL;
      value[n] = std::strtod(cell.c_str(), &end);
      if (end == cell.c_str()) {
        std::ostringstream msg;
        msg << "경로 파일 " << file << " " << lineno << "행: 숫자가 아닌 값 '" << cell << "'";
        throw std::runtime_error(msg.str());
      }
      ++n;
    }
    if (n < 5) {
      std::ostringstream msg;
      msg << "경로 파일 " << file << " " << lineno << "행: 열이 " << n << "개뿐이다(5개 필요)";
      throw std::runtime_error(msg.str());
    }
    PathPoint p;
    p.x = value[0];
    p.y = value[1];
    p.yaw = value[2];
    p.s = value[3];
    p.curvature = value[4];
    path.points_.push_back(p);
  }
  if (path.points_.size() < 2) throw std::runtime_error("경로 점이 2개보다 적다: " + file);
  return path;
}

std::size_t RefPath::nearest(double x, double y, long hint, std::size_t window) const {
  std::size_t begin = 0;
  std::size_t end = points_.size();
  if (hint >= 0 && window > 0) {
    const long lo = hint - static_cast<long>(window);
    const long hi = hint + static_cast<long>(window) + 1;
    begin = lo < 0 ? 0 : static_cast<std::size_t>(lo);
    end = hi > static_cast<long>(points_.size()) ? points_.size() : static_cast<std::size_t>(hi);
  }
  std::size_t best = begin;
  double best_d2 = -1.0;
  for (std::size_t i = begin; i < end; ++i) {
    const double dx = x - points_[i].x;
    const double dy = y - points_[i].y;
    const double d2 = dx * dx + dy * dy;
    if (best_d2 < 0.0 || d2 < best_d2) {
      best_d2 = d2;
      best = i;
    }
  }
  return best;
}

PathError RefPath::error(double x, double y, double yaw, std::size_t index) const {
  // 가장 가까운 점에서 경로 방향으로 투영해 s를 보간한다. 점 간격 0.05m라 선형 보간으로 충분하다.
  const std::size_t i = std::min(index, points_.size() - 1);
  const std::size_t j = (i + 1 < points_.size()) ? i + 1 : i;
  const PathPoint& a = points_[i];
  const PathPoint& b = points_[j];

  double tx = b.x - a.x;
  double ty = b.y - a.y;
  double seg = std::sqrt(tx * tx + ty * ty);
  if (seg < 1e-9) {
    tx = std::cos(a.yaw);
    ty = std::sin(a.yaw);
    seg = 1.0;
  } else {
    tx /= seg;
    ty /= seg;
  }
  const double dx = x - a.x;
  const double dy = y - a.y;
  const double along = dx * tx + dy * ty;

  PathError e;
  // 왼쪽을 +로 둔다. 경로 방향이 yaw_p일 때 e_y = -sin(yaw_p)dx + cos(yaw_p)dy 이고,
  // 이 부호에서 de_y/dt = v sin(e_psi)가 된다(선형화와 부호를 맞추기 위함).
  e.e_y = -ty * dx + tx * dy;
  e.e_psi = normalizeAngle(yaw - std::atan2(ty, tx));
  e.s = a.s + along;
  if (e.s < 0.0) e.s = 0.0;
  if (e.s > length()) e.s = length();
  e.curvature = a.curvature;
  e.index = i;
  return e;
}

double RefPath::curvatureAt(double s) const {
  if (points_.empty()) return 0.0;
  if (s <= points_.front().s) return points_.front().curvature;
  if (s >= points_.back().s) return points_.back().curvature;
  // s는 단조 증가라 이분 탐색이 가능하다.
  std::size_t lo = 0;
  std::size_t hi = points_.size() - 1;
  while (hi - lo > 1) {
    const std::size_t mid = (lo + hi) / 2;
    if (points_[mid].s <= s) {
      lo = mid;
    } else {
      hi = mid;
    }
  }
  return points_[lo].curvature;
}

}  // namespace mpc
}  // namespace conf_speed
