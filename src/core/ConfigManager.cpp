// botyarapix — core/ConfigManager.cpp
#include "core/ConfigManager.hpp"

#include <algorithm>
#include <fstream>
#include <iostream>
#include <limits>

#if defined(_WIN32)
#include <windows.h>
#endif

#include <nlohmann/json.hpp>

#include "core/PlatformPaths.hpp"

namespace bp {
namespace {

using nlohmann::json;

constexpr int kDefaultScale = 8;

int clampSize(int value) {
    return std::clamp(value, AppConfig::kMinSize, AppConfig::kMaxSize);
}

}  // namespace

void AppConfig::sanitize() {
    if (language != "ru" && language != "en") {
        language = "en";
    }
    lastWidth = clampSize(lastWidth);
    lastHeight = clampSize(lastHeight);
    if (lastScale < 1 || lastScale > 64) {
        lastScale = kDefaultScale;
    }
    if (lastGenerator.empty()) {
        lastGenerator = "random";
    }
}

ConfigManager::ConfigManager(std::filesystem::path path)
    : path_(path.empty() ? platform::configFile() : std::move(path)),
      config_() {
    config_.outputDirectory = platform::defaultOutputDirectory();
}

bool ConfigManager::exists() const {
    std::error_code ec;
    return fs::is_regular_file(path_, ec);
}

void ConfigManager::reset() {
    config_ = AppConfig{};
    config_.outputDirectory = platform::defaultOutputDirectory();
}

bool ConfigManager::load() {
    reset();
    if (!exists()) {
        return false;
    }

    std::ifstream in(path_);
    if (!in) {
        return false;
    }

    try {
        json root;
        in >> root;
        if (!root.is_object()) {
            return false;
        }

        // Каждое поле читаем отдельно и только при совпадении типа:
        // json.value<T> бросает исключение на несовпадении («lastWidth":"oops»,
        // "outputDirectory":null), и один битый ключ раньше сбрасывал ВЕСЬ
        // конфиг к значениям по умолчанию — язык, папку и всё остальное.
        auto readString = [&](const char* key, std::string& dest) {
            const auto it = root.find(key);
            if (it != root.end() && it->is_string()) {
                dest = it->get<std::string>();
            }
        };
        auto readInt = [&](const char* key, int& dest) {
            const auto it = root.find(key);
            if (it != root.end() && it->is_number()) {
                try {
                    const long long value = it->get<long long>();
                    dest = static_cast<int>(std::clamp<long long>(
                        value, std::numeric_limits<int>::min(), std::numeric_limits<int>::max()));
                } catch (const std::exception&) {
                    // не целое число — оставляем значение по умолчанию
                }
            }
        };

        readString("language", config_.language);
        readString("lastGenerator", config_.lastGenerator);
        readInt("lastWidth", config_.lastWidth);
        readInt("lastHeight", config_.lastHeight);
        readInt("lastScale", config_.lastScale);

        std::string outputDir;
        readString("outputDirectory", outputDir);
        if (!outputDir.empty()) {
            config_.outputDirectory = platform::expandUser(fs::path(outputDir));
        }
    } catch (const std::exception&) {
        reset();
        return false;
    }

    config_.sanitize();
    return true;
}

bool ConfigManager::save() {
    config_.sanitize();

    std::error_code ec;
    const fs::path parent = path_.parent_path();
    if (!parent.empty()) {
        fs::create_directories(parent, ec);
        if (ec) {
            return false;
        }
    }

    json root;
    root["$schema"] = "botyarapix/config/v1";
    root["language"] = config_.language;
    root["outputDirectory"] = platform::toUtf8(config_.outputDirectory);
    root["lastWidth"] = config_.lastWidth;
    root["lastHeight"] = config_.lastHeight;
    root["lastGenerator"] = config_.lastGenerator;
    root["lastScale"] = config_.lastScale;

    // Пишем во временный файл и переименовываем: конфиг не «побьётся» при сбое.
    fs::path tempPath = path_;
    tempPath += fs::path(".tmp");
    {
        std::ofstream out(tempPath, std::ios::trunc);
        if (!out) {
            return false;
        }
        out << root.dump(4) << '\n';
        if (!out) {
            return false;
        }
    }

#if defined(_WIN32)
    if (!MoveFileExW(tempPath.c_str(), path_.c_str(),
                     MOVEFILE_REPLACE_EXISTING | MOVEFILE_WRITE_THROUGH)) {
        fs::remove(tempPath, ec);
        return false;
    }
#else
    fs::rename(tempPath, path_, ec);
    if (ec) {
        fs::remove(tempPath, ec);
        return false;
    }
#endif
    return true;
}

}  // namespace bp
