// MVP 0 - single USB camera capture + timestamp + metadata log.
// No hardware-synchronized timestamp is available on this camera, so every
// row is stamped with the host system clock and explicitly marked as such
// (timestamp_source = system_clock_no_hw_sync).

#include <opencv2/opencv.hpp>

#include <chrono>
#include <csignal>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>

namespace {

// Both backends have been verified against a Logitech C922 camera:
// Windows/MSMF on the dev PC, Linux/V4L2 on the Jetson Orin Nano (JetPack 6.2.1).
#if defined(_WIN32)
constexpr auto kCaptureBackend = cv::CAP_MSMF;
#elif defined(__linux__)
constexpr auto kCaptureBackend = cv::CAP_V4L2;
#else
constexpr auto kCaptureBackend = cv::CAP_ANY;
#endif

volatile std::sig_atomic_t g_stop = 0;

void handle_sigint(int) { g_stop = 1; }

std::string iso8601_utc_now() {
    using namespace std::chrono;
    const auto now = system_clock::now();
    const auto t = system_clock::to_time_t(now);
    const auto ms = duration_cast<milliseconds>(now.time_since_epoch()) % 1000;

    std::tm tm_utc{};
#if defined(_WIN32)
    gmtime_s(&tm_utc, &t);
#else
    gmtime_r(&t, &tm_utc);
#endif

    std::ostringstream oss;
    oss << std::put_time(&tm_utc, "%Y-%m-%dT%H:%M:%S");
    oss << '.' << std::setfill('0') << std::setw(3) << ms.count() << 'Z';
    return oss.str();
}

std::string pixel_format_of(const cv::Mat& frame) {
    switch (frame.channels()) {
        case 1: return "GRAY8";
        case 3: return "BGR8";
        case 4: return "BGRA8";
        default: return "unknown";
    }
}

std::string zero_padded(long long value, int width) {
    std::ostringstream oss;
    oss << std::setfill('0') << std::setw(width) << value;
    return oss.str();
}

std::string csv_escape(const std::string& value) {
    if (value.find_first_of(",\"\n") == std::string::npos) return value;
    std::string escaped = "\"";
    for (char c : value) {
        if (c == '"') escaped += '"';
        escaped += c;
    }
    escaped += '"';
    return escaped;
}

}  // namespace

int main(int argc, char** argv) {
    int device_index = 0;
    std::string camera_id = "cam0";
    std::string log_path = "sensor_recorder_log.csv";
    std::string frames_dir;  // empty = frame saving disabled

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--device" && i + 1 < argc) {
            device_index = std::stoi(argv[++i]);
        } else if (arg == "--camera-id" && i + 1 < argc) {
            camera_id = argv[++i];
        } else if (arg == "--log" && i + 1 < argc) {
            log_path = argv[++i];
        } else if (arg == "--save-frames" && i + 1 < argc) {
            frames_dir = argv[++i];
        } else {
            std::cerr << "Unknown or incomplete argument: " << arg << "\n"
                       << "Usage: sensor_recorder [--device N] [--camera-id ID] [--log PATH] "
                          "[--save-frames DIR]\n";
            return 1;
        }
    }

    if (!frames_dir.empty()) {
        std::error_code ec;
        std::filesystem::create_directories(frames_dir, ec);
        if (ec) {
            std::cerr << "Failed to create frames directory: " << frames_dir << " (" << ec.message()
                       << ")\n";
            return 1;
        }
    }

    std::signal(SIGINT, handle_sigint);

    cv::VideoCapture cap(device_index, kCaptureBackend);
    if (!cap.isOpened()) {
        std::cerr << "Failed to open camera device " << device_index << ".\n";
        return 1;
    }

    std::ofstream log(log_path, std::ios::out | std::ios::trunc);
    if (!log.is_open()) {
        std::cerr << "Failed to open log file: " << log_path << "\n";
        return 1;
    }
    log << "frame_id,sensor_timestamp_utc,timestamp_source,camera_id,width,height,"
           "pixel_format,exposure,gain,frame_validity,frame_file\n";

    std::cout << "Opened device " << device_index << " via " << cap.getBackendName()
              << ". Negotiated " << cap.get(cv::CAP_PROP_FRAME_WIDTH) << "x"
              << cap.get(cv::CAP_PROP_FRAME_HEIGHT) << " @ " << cap.get(cv::CAP_PROP_FPS)
              << " fps.\n";
    std::cout << "Logging to " << log_path << ". Press Ctrl+C to stop.\n";

    long long frame_id = 0;
    long long valid_count = 0;
    long long invalid_count = 0;
    int consecutive_invalid = 0;
    cv::Mat frame;

    while (!g_stop) {
        const bool read_ok = cap.read(frame);
        const std::string ts = iso8601_utc_now();
        const bool valid = read_ok && !frame.empty();

        const int width = valid ? frame.cols : 0;
        const int height = valid ? frame.rows : 0;
        const std::string pixel_format = valid ? pixel_format_of(frame) : "n/a";
        const double exposure = cap.get(cv::CAP_PROP_EXPOSURE);
        const double gain = cap.get(cv::CAP_PROP_GAIN);

        std::string frame_file;
        if (valid && !frames_dir.empty()) {
            frame_file = camera_id + "_" + zero_padded(frame_id, 8) + ".jpg";
            const std::string full_path = (std::filesystem::path(frames_dir) / frame_file).string();
            if (!cv::imwrite(full_path, frame, {cv::IMWRITE_JPEG_QUALITY, 90})) {
                std::cerr << "[frame " << frame_id << "] failed to write frame image: " << full_path
                           << "\n";
                frame_file.clear();
            }
        }

        log << frame_id << ',' << ts << ',' << "system_clock_no_hw_sync" << ','
            << csv_escape(camera_id) << ',' << width << ',' << height << ',' << pixel_format
            << ',' << exposure << ',' << gain << ',' << (valid ? "true" : "false") << ','
            << csv_escape(frame_file) << '\n';

        if (valid) {
            ++valid_count;
            consecutive_invalid = 0;
        } else {
            ++invalid_count;
            ++consecutive_invalid;
            std::cerr << "[frame " << frame_id << "] capture failed (frame_validity=false)\n";
            if (consecutive_invalid >= 50) {
                std::cerr << "Too many consecutive invalid frames; stopping (degraded state).\n";
                break;
            }
        }

        if (frame_id % 30 == 0) {
            log.flush();
            std::cout << "frame " << frame_id << " valid=" << valid_count
                      << " invalid=" << invalid_count << "\r" << std::flush;
        }

        ++frame_id;
    }

    log.flush();
    log.close();
    cap.release();

    std::cout << "\nStopped. Total frames: " << frame_id << ", valid: " << valid_count
              << ", invalid: " << invalid_count << "\n";
    return 0;
}
