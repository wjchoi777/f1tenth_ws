// 선형 MPC 주행 노드 (M3). 조향과 속도를 /ackermann_cmd로 낸다.
//
// 이 노드가 지키는 설계 약속(docs/experiment_design.md 1.3, 6.1, 6.2):
//  - Confidence는 목표 속도만 바꾼다. 비용 가중치와 제약은 조건(B0/B1/P)과 Confidence에 따라
//    절대 바뀌지 않는다. 이 노드의 fail-safe도 v_ref를 깎는 방식이라 이 약속을 깨지 않는다.
//  - 정지는 localization에 의존하지 않는다. /trial/distance(VESC 오도메트리)로 판정한다.
//  - 최저 속도 제한(v_min)은 주행 중에만 걸고, 정지·비상정지·disabled는 반드시 0을 낸다.
//  - 정지 쪽이 항상 이긴다. tick()의 우선순위가 그것이다.
//
// 기존 speed_controller_node.py와 같은 /ackermann_cmd에 발행하므로 둘을 같이 띄우면 안 된다.
// 운영은 car.launch controller:=false + mpc.launch 조합이다(docs/mpc_car_launch_integration.md).
#include <algorithm>
#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include <ackermann_msgs/AckermannDriveStamped.h>
#include <geometry_msgs/PoseWithCovarianceStamped.h>
#include <nav_msgs/Odometry.h>
#include <ros/ros.h>
#include <std_msgs/Bool.h>
#include <std_msgs/Float64.h>
#include <tf2_ros/buffer.h>
#include <tf2_ros/transform_listener.h>

#include <conf_speed/Confidence.h>
#include <conf_speed/MpcDebug.h>

#include "mpc_core.h"
#include "ref_path.h"

namespace conf_speed {
namespace mpc {
namespace {

double yawOf(double qx, double qy, double qz, double qw) {
  return std::atan2(2.0 * (qw * qz + qx * qy), 1.0 - 2.0 * (qy * qy + qz * qz));
}

// 파라미터는 기본값 없이 읽는다. 빠뜨린 값을 조용히 기본값으로 돌리면 실험 숫자가 어긋난다.
template <typename T>
T must(const ros::NodeHandle& nh, const std::string& name) {
  T value;
  if (!nh.getParam(name, value)) {
    throw std::runtime_error("mpc: 필수 파라미터가 없다: " + nh.resolveName(name));
  }
  return value;
}

double clampTo(double v, double lo, double hi) { return std::min(hi, std::max(lo, v)); }

}  // namespace

class MpcNode {
 public:
  MpcNode(ros::NodeHandle& nh, ros::NodeHandle& pnh);
  void tick(const ros::TimerEvent&);

 private:
  enum Mode {
    MODE_ESTOP,
    MODE_ESTOP_LOST,
    MODE_DISABLED,
    MODE_NO_POSE,
    MODE_STALE_POSE,
    MODE_STOP_HARD,
    MODE_SOLVE_FAIL,
    MODE_STOP_ZONE,
    MODE_NO_VREF,
    MODE_CONF_FAILSAFE,
    MODE_DRIVE
  };
  static const char* modeName(Mode m);

  void onAmclPose(const geometry_msgs::PoseWithCovarianceStamped::ConstPtr& msg);
  void onOdom(const nav_msgs::Odometry::ConstPtr& msg);
  void onVref(const std_msgs::Float64::ConstPtr& msg);
  void onEnable(const std_msgs::Bool::ConstPtr& msg);
  void onEstop(const std_msgs::Bool::ConstPtr& msg);
  void onDistance(const std_msgs::Float64::ConstPtr& msg);
  void onConfidence(const conf_speed::Confidence::ConstPtr& msg);

  bool currentPose(const ros::Time& now, double* x, double* y, double* yaw, double* age,
                   std::string* error);
  void publishCmd(const ros::Time& now, Mode mode, double speed, double steering, double accel,
                  const MpcResult* result, const MpcInput* input, const PathError* err,
                  double pose_age, const std::string& note);

  ros::NodeHandle nh_;
  ros::NodeHandle pnh_;

  MpcConfig cfg_;
  std::unique_ptr<LinearMpc> mpc_;
  std::unique_ptr<RefPath> path_;

  double rate_;
  double v_min_;
  double stop_epsilon_;
  double delay_;
  bool use_tf_;
  std::string map_frame_;
  std::string base_frame_;
  std::size_t search_window_;
  double stop_zone_start_;
  double stop_zone_end_;

  // fail-safe 설정
  double pose_timeout_;
  double v_ref_timeout_;
  double conf_timeout_;
  bool require_confidence_;
  double conf_min_;
  double conf_drop_;
  double conf_drop_window_;
  double conf_failsafe_speed_;
  double conf_hold_;
  double estop_timeout_;
  int solve_fail_limit_;

  // 입력
  tf2_ros::Buffer buffer_;
  tf2_ros::TransformListener listener_;
  geometry_msgs::PoseWithCovarianceStamped amcl_pose_;
  bool has_amcl_pose_;
  double v_meas_;
  double v_ref_in_;
  ros::Time v_ref_stamp_;
  bool has_v_ref_;
  bool enabled_;
  bool estop_;
  // Bool 메시지에는 header가 없어서 받은 시각을 직접 적어 둔다.
  ros::Time estop_stamp_;
  bool has_estop_;
  double distance_;
  bool has_distance_;
  conf_speed::Confidence conf_;
  bool has_conf_;
  double conf_window_value_;
  ros::Time conf_window_stamp_;
  // 급락은 한 주기만 보이는 사건이다. 그때만 감속하면 사실상 아무 일도 하지 않는 것과 같아서
  // 한 번 걸리면 conf_hold_ 동안 감속을 유지한다.
  ros::Time conf_failsafe_until_;

  // 상태
  long path_hint_;
  double delta_prev_;
  double a_prev_;
  int solve_fail_count_;

  ros::Publisher drive_pub_;
  ros::Publisher debug_pub_;
  std::vector<ros::Subscriber> subs_;
  ros::Timer timer_;
};

const char* MpcNode::modeName(Mode m) {
  switch (m) {
    case MODE_ESTOP: return "estop";
    case MODE_ESTOP_LOST: return "estop_lost";
    case MODE_DISABLED: return "disabled";
    case MODE_NO_POSE: return "no_pose";
    case MODE_STALE_POSE: return "stale_pose";
    case MODE_STOP_HARD: return "stop_hard";
    case MODE_SOLVE_FAIL: return "solve_fail";
    case MODE_STOP_ZONE: return "stop_zone";
    case MODE_NO_VREF: return "no_v_ref";
    case MODE_CONF_FAILSAFE: return "conf_failsafe";
    default: return "drive";
  }
}

MpcNode::MpcNode(ros::NodeHandle& nh, ros::NodeHandle& pnh)
    : nh_(nh),
      pnh_(pnh),
      listener_(buffer_),
      has_amcl_pose_(false),
      v_meas_(0.0),
      v_ref_in_(0.0),
      has_v_ref_(false),
      enabled_(false),
      estop_(false),
      has_estop_(false),
      distance_(0.0),
      has_distance_(false),
      has_conf_(false),
      conf_window_value_(-1.0),
      path_hint_(-1),
      delta_prev_(0.0),
      a_prev_(0.0),
      solve_fail_count_(0) {
  // 차량 실측값과 코스 기하는 course.yaml 한 곳에서만 읽는다(AGENTS.md). mpc.yaml에 다시 적지 않는다.
  cfg_.wheelbase = must<double>(pnh_, "course/vehicle/wheelbase");
  cfg_.max_steering = must<double>(pnh_, "course/vehicle/max_steering");
  const double car_width = must<double>(pnh_, "course/vehicle/width");
  const double corridor_width = must<double>(pnh_, "course/corridor/width");
  const double lateral_margin = must<double>(pnh_, "mpc/lateral_margin");
  // 소프트 제약 한계 = 복도 반폭 - 차 반폭 - 여유
  cfg_.e_y_limit = corridor_width / 2.0 - car_width / 2.0 - lateral_margin;

  cfg_.horizon = must<int>(pnh_, "mpc/horizon");
  cfg_.dt = must<double>(pnh_, "mpc/dt");
  cfg_.q_y = must<double>(pnh_, "mpc/weights/q_y");
  cfg_.q_psi = must<double>(pnh_, "mpc/weights/q_psi");
  cfg_.q_v = must<double>(pnh_, "mpc/weights/q_v");
  cfg_.r_delta = must<double>(pnh_, "mpc/weights/r_delta");
  cfg_.r_ddelta = must<double>(pnh_, "mpc/weights/r_ddelta");
  cfg_.r_a = must<double>(pnh_, "mpc/weights/r_a");
  cfg_.r_da = must<double>(pnh_, "mpc/weights/r_da");
  const double terminal_scale = must<double>(pnh_, "mpc/weights/terminal_scale");
  cfg_.q_y_terminal = cfg_.q_y * terminal_scale;
  cfg_.q_psi_terminal = cfg_.q_psi * terminal_scale;
  cfg_.q_v_terminal = must<double>(pnh_, "mpc/weights/q_v_terminal");
  cfg_.max_steering_rate = must<double>(pnh_, "mpc/limits/max_steering_rate");
  cfg_.a_min = must<double>(pnh_, "mpc/limits/a_min");
  cfg_.a_max = must<double>(pnh_, "mpc/limits/a_max");
  cfg_.v_max = must<double>(pnh_, "mpc/limits/v_max");
  cfg_.w_slack_quad = must<double>(pnh_, "mpc/slack/w_quad");
  cfg_.w_slack_lin = must<double>(pnh_, "mpc/slack/w_lin");
  cfg_.v_lin_min = must<double>(pnh_, "mpc/v_lin_min");
  cfg_.max_iter = must<int>(pnh_, "mpc/solver/max_iter");
  cfg_.eps_abs = must<double>(pnh_, "mpc/solver/eps_abs");
  cfg_.eps_rel = must<double>(pnh_, "mpc/solver/eps_rel");
  cfg_.time_limit = must<double>(pnh_, "mpc/solver/time_limit");
  cfg_.warm_start = must<bool>(pnh_, "mpc/solver/warm_start");
  cfg_.polish = must<bool>(pnh_, "mpc/solver/polish");

  rate_ = must<double>(pnh_, "rate");
  v_min_ = must<double>(pnh_, "mpc/limits/v_min");
  stop_epsilon_ = must<double>(pnh_, "mpc/limits/stop_epsilon");
  delay_ = must<double>(pnh_, "mpc/delay_compensation");
  use_tf_ = (must<std::string>(pnh_, "pose_source") == "tf");
  map_frame_ = must<std::string>(pnh_, "map_frame");
  base_frame_ = must<std::string>(pnh_, "base_frame");
  search_window_ = static_cast<std::size_t>(must<int>(pnh_, "mpc/path_search_window"));

  pose_timeout_ = must<double>(pnh_, "failsafe/pose_timeout");
  v_ref_timeout_ = must<double>(pnh_, "failsafe/v_ref_timeout");
  conf_timeout_ = must<double>(pnh_, "failsafe/confidence_timeout");
  require_confidence_ = must<bool>(pnh_, "failsafe/require_confidence");
  conf_min_ = must<double>(pnh_, "failsafe/confidence_min");
  conf_drop_ = must<double>(pnh_, "failsafe/confidence_drop");
  conf_drop_window_ = must<double>(pnh_, "failsafe/confidence_drop_window");
  conf_failsafe_speed_ = must<double>(pnh_, "failsafe/speed");
  conf_hold_ = must<double>(pnh_, "failsafe/confidence_hold_s");
  estop_timeout_ = must<double>(pnh_, "failsafe/estop_timeout");
  solve_fail_limit_ = must<int>(pnh_, "failsafe/solve_fail_limit");

  if (!(0.0 < v_min_ && v_min_ <= cfg_.v_max)) {
    throw std::runtime_error("mpc: 0 < v_min <= v_max 여야 한다");
  }
  if (conf_failsafe_speed_ > cfg_.v_max) {
    throw std::runtime_error("mpc: failsafe/speed가 v_max보다 크다");
  }

  // 정지 구간은 course.yaml의 고른 배치에서 읽는다. 여기서 숫자를 다시 적지 않는다.
  const std::string preset = must<std::string>(pnh_, "course/zones_preset");
  const std::vector<double> stop_zone =
      must<std::vector<double> >(pnh_, "course/zone_presets/" + preset + "/stop");
  if (stop_zone.size() != 2 || stop_zone[0] >= stop_zone[1]) {
    throw std::runtime_error("mpc: course의 정지 구간이 [시작, 끝] 형식이 아니다");
  }
  stop_zone_start_ = stop_zone[0];
  stop_zone_end_ = stop_zone[1];

  path_.reset(new RefPath(RefPath::loadCsv(must<std::string>(pnh_, "path_file"))));
  mpc_.reset(new LinearMpc(cfg_));

  ROS_INFO("mpc: N=%d dt=%.3f L=%.3f e_y_limit=%.3f 정지구간 %.2f~%.2fm 경로 %.2fm(%zu점)",
           cfg_.horizon, cfg_.dt, cfg_.wheelbase, cfg_.e_y_limit, stop_zone_start_,
           stop_zone_end_, path_->length(), path_->size());

  drive_pub_ = nh_.advertise<ackermann_msgs::AckermannDriveStamped>(
      must<std::string>(pnh_, "drive_topic"), 10);
  debug_pub_ = nh_.advertise<conf_speed::MpcDebug>(must<std::string>(pnh_, "debug_topic"), 10);

  subs_.push_back(nh_.subscribe(must<std::string>(pnh_, "odom_topic"), 10, &MpcNode::onOdom, this));
  subs_.push_back(
      nh_.subscribe(must<std::string>(pnh_, "v_ref_topic"), 10, &MpcNode::onVref, this));
  subs_.push_back(
      nh_.subscribe(must<std::string>(pnh_, "enable_topic"), 10, &MpcNode::onEnable, this));
  subs_.push_back(
      nh_.subscribe(must<std::string>(pnh_, "estop_topic"), 10, &MpcNode::onEstop, this));
  subs_.push_back(
      nh_.subscribe(must<std::string>(pnh_, "distance_topic"), 10, &MpcNode::onDistance, this));
  subs_.push_back(nh_.subscribe(must<std::string>(pnh_, "confidence_topic"), 10,
                                &MpcNode::onConfidence, this));
  if (!use_tf_) {
    subs_.push_back(nh_.subscribe(must<std::string>(pnh_, "amcl_pose_topic"), 10,
                                  &MpcNode::onAmclPose, this));
  }

  timer_ = nh_.createTimer(ros::Duration(1.0 / rate_), &MpcNode::tick, this);
}

void MpcNode::onAmclPose(const geometry_msgs::PoseWithCovarianceStamped::ConstPtr& msg) {
  amcl_pose_ = *msg;
  has_amcl_pose_ = true;
}

void MpcNode::onOdom(const nav_msgs::Odometry::ConstPtr& msg) {
  // VESC 오도메트리의 전진 속도. AMCL pose를 미분하지 않는다(masking이 속도 입력에 섞이면 안 된다).
  v_meas_ = msg->twist.twist.linear.x;
}

void MpcNode::onVref(const std_msgs::Float64::ConstPtr& msg) {
  v_ref_in_ = msg->data;
  v_ref_stamp_ = ros::Time::now();
  has_v_ref_ = true;
}

void MpcNode::onEnable(const std_msgs::Bool::ConstPtr& msg) {
  enabled_ = msg->data;
  ROS_INFO("mpc: enabled=%s", enabled_ ? "true" : "false");
}

void MpcNode::onEstop(const std_msgs::Bool::ConstPtr& msg) {
  // 래치와 해제는 비상 정지 노드(estop_node.py)가 한다. 이 노드는 받은 값을 그대로 쓴다.
  // 그래야 해제 조건(장애물 사라짐 + 차가 멈춤)이 한 곳에만 있다.
  estop_ = msg->data;
  estop_stamp_ = ros::Time::now();
  has_estop_ = true;
  if (estop_) ROS_WARN_THROTTLE(1.0, "mpc: 비상 정지 입력을 받았다");
}

void MpcNode::onDistance(const std_msgs::Float64::ConstPtr& msg) {
  distance_ = msg->data;
  has_distance_ = true;
}

void MpcNode::onConfidence(const conf_speed::Confidence::ConstPtr& msg) {
  conf_ = *msg;
  has_conf_ = true;
}

bool MpcNode::currentPose(const ros::Time& now, double* x, double* y, double* yaw, double* age,
                          std::string* error) {
  if (use_tf_) {
    geometry_msgs::TransformStamped tf;
    try {
      tf = buffer_.lookupTransform(map_frame_, base_frame_, ros::Time(0));
    } catch (const tf2::TransformException& e) {
      *error = e.what();
      return false;
    }
    *age = (now - tf.header.stamp).toSec();
    *x = tf.transform.translation.x;
    *y = tf.transform.translation.y;
    *yaw = yawOf(tf.transform.rotation.x, tf.transform.rotation.y, tf.transform.rotation.z,
                 tf.transform.rotation.w);
    return true;
  }
  if (!has_amcl_pose_) {
    *error = "amcl pose를 아직 받지 못했다";
    return false;
  }
  *age = (now - amcl_pose_.header.stamp).toSec();
  *x = amcl_pose_.pose.pose.position.x;
  *y = amcl_pose_.pose.pose.position.y;
  *yaw = yawOf(amcl_pose_.pose.pose.orientation.x, amcl_pose_.pose.pose.orientation.y,
               amcl_pose_.pose.pose.orientation.z, amcl_pose_.pose.pose.orientation.w);
  return true;
}

void MpcNode::publishCmd(const ros::Time& now, Mode mode, double speed, double steering,
                         double accel, const MpcResult* result, const MpcInput* input,
                         const PathError* err, double pose_age, const std::string& note) {
  ackermann_msgs::AckermannDriveStamped cmd;
  cmd.header.stamp = now;
  cmd.header.frame_id = base_frame_;
  cmd.drive.speed = speed;
  cmd.drive.steering_angle = steering;
  drive_pub_.publish(cmd);

  // 다음 주기의 변화율 제약 기준은 "실제로 낸 값"이다. QP가 낸 값이 아니다.
  delta_prev_ = steering;
  a_prev_ = accel;

  conf_speed::MpcDebug dbg;
  dbg.header.stamp = now;
  dbg.header.frame_id = base_frame_;
  dbg.mode = modeName(mode);
  dbg.note = note;
  dbg.speed_cmd = speed;
  dbg.steering_cmd = steering;
  dbg.accel_cmd = accel;
  dbg.pose_age = pose_age;
  dbg.distance = has_distance_ ? distance_ : -1.0;
  dbg.has_distance = has_distance_;
  dbg.e_y_limit = cfg_.e_y_limit;
  dbg.v_ref_in = has_v_ref_ ? v_ref_in_ : -1.0;
  dbg.v_ref_age = has_v_ref_ ? (now - v_ref_stamp_).toSec() : -1.0;
  dbg.confidence = has_conf_ ? conf_.confidence : -1.0;
  dbg.confidence_age = has_conf_ ? (now - conf_.header.stamp).toSec() : -1.0;
  dbg.confidence_stale = has_conf_ ? conf_.stale : true;
  dbg.solve_fail_count = solve_fail_count_;
  if (err != NULL) {
    dbg.e_y = err->e_y;
    dbg.e_psi = err->e_psi;
    dbg.path_s = err->s;
    dbg.curvature = err->curvature;
  }
  if (input != NULL) {
    dbg.v = input->v;
    dbg.v_ref_used = input->v_ref;
    dbg.e_y_predicted = input->e_y;
    dbg.e_psi_predicted = input->e_psi;
  }
  if (result != NULL) {
    dbg.solved = result->solved;
    dbg.solver_status = result->status_val;
    dbg.iterations = result->iterations;
    dbg.solve_time_ms = result->solve_time_ms;
    dbg.slack_used = result->slack_used;
    dbg.slack_max = result->slack_max;
    dbg.pred_e_y = result->pred_e_y;
    dbg.pred_e_psi = result->pred_e_psi;
    dbg.pred_v = result->pred_v;
    dbg.pred_delta = result->pred_delta;
    dbg.pred_a = result->pred_a;
  } else {
    dbg.solved = false;
    dbg.solver_status = 0;
    dbg.iterations = 0;
    dbg.solve_time_ms = 0.0;
    dbg.slack_used = false;
    dbg.slack_max = 0.0;
  }
  debug_pub_.publish(dbg);
}

void MpcNode::tick(const ros::TimerEvent&) {
  const ros::Time now = ros::Time::now();

  // --- 우선순위 1: 무조건 정지. 어떤 계산보다 먼저 본다 ---
  if (estop_) {
    publishCmd(now, MODE_ESTOP, 0.0, 0.0, 0.0, NULL, NULL, NULL, -1.0, "");
    return;
  }
  // 비상 정지 노드가 죽으면 마지막 false가 남아 보호가 조용히 사라진다. 한 번이라도 받은 뒤에는
  // 끊김을 정지로 본다. 한 번도 받지 않았으면 검사하지 않는다(그 노드 없이 MPC만 띄우는 점검용).
  if (has_estop_ && estop_timeout_ > 0.0 &&
      (now - estop_stamp_).toSec() > estop_timeout_) {
    publishCmd(now, MODE_ESTOP_LOST, 0.0, 0.0, 0.0, NULL, NULL, NULL, -1.0,
               "비상 정지 노드가 끊겼다");
    return;
  }
  if (!enabled_) {
    // 비활성의 0 명령은 정지다. 최저 속도 제한 대상이 아니다.
    publishCmd(now, MODE_DISABLED, 0.0, 0.0, 0.0, NULL, NULL, NULL, -1.0, "");
    return;
  }
  // 주행 거리 기반 정지. 정지 구간 끝을 넘으면 계산하지 않고 0을 낸다.
  if (has_distance_ && distance_ >= stop_zone_end_) {
    publishCmd(now, MODE_STOP_HARD, 0.0, 0.0, 0.0, NULL, NULL, NULL, -1.0, "정지 구간 끝");
    return;
  }

  // --- 우선순위 2: pose가 없으면 조향을 계산할 수 없다 ---
  double x = 0.0, y = 0.0, yaw = 0.0, pose_age = -1.0;
  std::string pose_error;
  if (!currentPose(now, &x, &y, &yaw, &pose_age, &pose_error)) {
    publishCmd(now, MODE_NO_POSE, 0.0, 0.0, 0.0, NULL, NULL, NULL, pose_age, pose_error);
    return;
  }
  if (pose_age > pose_timeout_) {
    publishCmd(now, MODE_STALE_POSE, 0.0, 0.0, 0.0, NULL, NULL, NULL, pose_age, "");
    return;
  }

  // --- 상태 계산 ---
  const std::size_t idx = path_->nearest(x, y, path_hint_, search_window_);
  path_hint_ = static_cast<long>(idx);
  const PathError err = path_->error(x, y, yaw, idx);

  MpcInput in;
  in.e_y = err.e_y;
  in.e_psi = err.e_psi;
  in.v = std::max(0.0, v_meas_);
  in.curvature = err.curvature;
  in.delta_prev = delta_prev_;
  in.a_prev = a_prev_;

  // 지연 보상: 측정 시점부터 명령이 실제로 바퀴에 먹히는 시점까지 상태를 앞당긴다.
  // 보상하지 않으면 조향이 항상 한 발 늦어 직선에서도 좌우로 흔들린다.
  if (delay_ > 0.0) {
    const double v = in.v;
    in.e_y += v * std::sin(in.e_psi) * delay_;
    in.e_psi += (v * std::tan(in.delta_prev) / cfg_.wheelbase - in.curvature * v) * delay_;
    in.e_psi = normalizeAngle(in.e_psi);
    in.v = std::max(0.0, v + in.a_prev * delay_);
  }

  // --- 목표 속도 결정. Confidence는 여기(목표 속도)에만 들어간다 ---
  Mode mode = MODE_DRIVE;
  std::string note;
  double v_ref = 0.0;
  const double v_ref_age = has_v_ref_ ? (now - v_ref_stamp_).toSec() : -1.0;
  if (!has_v_ref_ || v_ref_age > v_ref_timeout_) {
    // v_ref가 끊기면 정지가 아니라 감속이다. QP가 가속 하한으로 속도를 0까지 내린다.
    mode = MODE_NO_VREF;
    note = has_v_ref_ ? "v_ref가 오래됐다" : "v_ref를 아직 받지 못했다";
  } else {
    v_ref = clampTo(v_ref_in_, 0.0, cfg_.v_max);
  }

  // Confidence fail-safe. 값이 바닥이거나 창 안에서 급락하면 목표 속도를 낮춘다.
  const double conf_age = has_conf_ ? (now - conf_.header.stamp).toSec() : -1.0;
  bool conf_bad = false;
  if (require_confidence_ && (!has_conf_ || conf_age > conf_timeout_)) {
    conf_bad = true;
    note = "Confidence가 끊겼다";
  } else if (has_conf_ && conf_age <= conf_timeout_) {
    if (conf_.stale || conf_.confidence < conf_min_) {
      conf_bad = true;
      note = "Confidence가 하한 아래다";
    }
    if (conf_window_value_ < 0.0) {
      conf_window_value_ = conf_.confidence;
      conf_window_stamp_ = now;
    } else if ((now - conf_window_stamp_).toSec() >= conf_drop_window_) {
      const double drop = conf_window_value_ - conf_.confidence;
      if (drop >= conf_drop_) {
        conf_bad = true;
        note = "Confidence가 급락했다";
      }
      conf_window_value_ = conf_.confidence;
      conf_window_stamp_ = now;
    }
  }
  if (conf_bad) {
    conf_failsafe_until_ = now + ros::Duration(conf_hold_);
  }
  if (now < conf_failsafe_until_) {
    if (v_ref > conf_failsafe_speed_) v_ref = conf_failsafe_speed_;
    // 목표 속도가 이미 더 낮아도(v_ref 노드가 먼저 깎은 경우) 기록은 남긴다. 그래야 로그에서
    // "어느 쪽이 속도를 깎았는지" 구분할 수 있다.
    mode = MODE_CONF_FAILSAFE;
    if (note.empty()) note = "Confidence fail-safe 유지";
  }

  // 주행 거리 기반 감속. 정지 구간에 들어오면 목표 속도를 0으로 둔다. 정지 쪽이 이긴다.
  const bool in_stop_zone = has_distance_ && distance_ >= stop_zone_start_;
  if (in_stop_zone) {
    v_ref = 0.0;
    mode = MODE_STOP_ZONE;
  }
  in.v_ref = v_ref;

  // --- QP ---
  MpcResult r;
  try {
    r = mpc_->solve(in);
  } catch (const std::exception& e) {
    ROS_ERROR_THROTTLE(1.0, "mpc: solve 예외: %s", e.what());
    r.solved = false;
  }
  if (!r.solved) {
    ++solve_fail_count_;
    ROS_WARN_THROTTLE(1.0, "mpc: QP 풀이 실패 status=%d 연속 %d회", r.status_val,
                      solve_fail_count_);
    if (solve_fail_count_ >= solve_fail_limit_) {
      publishCmd(now, MODE_SOLVE_FAIL, 0.0, 0.0, 0.0, &r, &in, &err, pose_age,
                 "연속 실패 한계 초과, 정지");
      return;
    }
    // 한두 번 실패는 조향을 유지하고 감속한다. 조향을 0으로 되돌리면 복도에서 더 위험하다.
    const double speed = std::max(0.0, in.v + cfg_.a_min * (1.0 / rate_));
    publishCmd(now, MODE_SOLVE_FAIL, speed < stop_epsilon_ ? 0.0 : speed, delta_prev_, cfg_.a_min,
               &r, &in, &err, pose_age, "감속");
    return;
  }
  solve_fail_count_ = 0;

  double speed = r.v_next;
  // 최저 속도 제한은 주행 중에만 적용한다. 목표 속도가 0인 정지 명령을 v_min으로 올리면 안 된다.
  if (v_ref > 0.0 && speed > 0.0) speed = std::max(speed, v_min_);
  speed = clampTo(speed, 0.0, cfg_.v_max);
  // QP 해는 정확히 0이 아니라 수 mm/s가 남는다. 그 값을 계속 내면 차가 기어간다.
  if (v_ref <= 0.0 && speed < stop_epsilon_) speed = 0.0;

  publishCmd(now, mode, speed, r.delta, r.accel, &r, &in, &err, pose_age, note);
}

}  // namespace mpc
}  // namespace conf_speed

int main(int argc, char** argv) {
  ros::init(argc, argv, "mpc");
  ros::NodeHandle nh;
  ros::NodeHandle pnh("~");
  try {
    conf_speed::mpc::MpcNode node(nh, pnh);
    ros::spin();
  } catch (const std::exception& e) {
    // 설정이 틀렸으면 0 명령도 내지 않고 죽는다. 반쯤 설정된 제어기가 도는 것이 더 위험하다.
    ROS_FATAL("mpc: 시작 실패: %s", e.what());
    return 1;
  }
  return 0;
}
