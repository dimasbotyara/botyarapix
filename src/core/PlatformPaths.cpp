// botyarapix — core/PlatformPaths.cpp
#include "core/PlatformPaths.hpp"

#include <cstdlib>
#include <system_error>

#if defined(_WIN32)
#include <windows.h>
#else
#include <pwd.h>
#include <sys/types.h>
#include <unistd.h>
#endif

namespace bp::platform {
namespace {

fs::path envPath(const char* name) {
#if defined(_WIN32)
    // Windows environment variables are UTF-16. Keeping them as a native path
    // prevents config paths containing non-ASCII user names from being corrupted.
    wchar_t buffer[32768];
    const DWORD length = GetEnvironmentVariableW(
        std::wstring(name, name + std::char_traits<char>::length(name)).c_str(), buffer,
        static_cast<DWORD>(sizeof(buffer) / sizeof(buffer[0])));
    if (length == 0 || length >= sizeof(buffer) / sizeof(buffer[0])) {
        return {};
    }
    return fs::path(std::wstring(buffer, length));
#else
    const char* value = std::getenv(name);
    if (value == nullptr || *value == '\0') {
        return {};
    }
    return fs::path(value);
#endif
}

fs::path systemHomeDirectory() {
#if defined(_WIN32)
    return {};
#else
    const passwd* entry = getpwuid(getuid());
    return entry != nullptr && entry->pw_dir != nullptr ? fs::path(entry->pw_dir) : fs::path{};
#endif
}

fs::path tempDirectory() {
    std::error_code ec;
    const fs::path path = fs::temp_directory_path(ec);
    return ec ? fs::path{} : path;
}

}  // namespace

fs::path homeDirectory() {
#if defined(_WIN32)
    fs::path home = envPath("USERPROFILE");
    if (home.empty()) {
        const fs::path drive = envPath("HOMEDRIVE");
        const fs::path tail = envPath("HOMEPATH");
        if (!drive.empty() && !tail.empty()) {
            home = drive / tail;
        }
    }
    return home.is_absolute() ? home : fs::path{};
#else
    fs::path home = envPath("HOME");
    // HOME is required to be absolute; a relative value would silently turn
    // every derived path (config, pictures) into a cwd-relative one.
    if (home.empty() || !home.is_absolute()) {
        home = systemHomeDirectory();
    }
    return home.is_absolute() ? home : fs::path{};
#endif
}

fs::path configDirectory() {
    fs::path base;
#if defined(_WIN32)
    base = envPath("APPDATA");
    if (base.empty()) {
        base = envPath("LOCALAPPDATA");
    }
    if (base.empty() && !homeDirectory().empty()) {
        base = homeDirectory() / "AppData" / "Roaming";
    }
#elif defined(__APPLE__)
    if (!homeDirectory().empty()) {
        base = homeDirectory() / "Library" / "Application Support";
    }
#else
    base = envPath("XDG_CONFIG_HOME");
    // XDG_CONFIG_HOME is required to be absolute. Ignore a relative value rather
    // than accidentally creating configuration files in the working directory.
    if (base.empty() || !base.is_absolute()) {
        base = homeDirectory().empty() ? fs::path{} : homeDirectory() / ".config";
    }
#endif
    if (base.empty() || !base.is_absolute()) {
        // Last resort for restricted environments with no discoverable home dir.
        // Never fall back to the current working directory or the project tree.
        base = tempDirectory();
    }
    return base.empty() || !base.is_absolute() ? fs::path{} : base / "botyarapix";
}

fs::path configFile() { return configDirectory() / "config.json"; }

fs::path defaultOutputDirectory() {
    const fs::path home = homeDirectory();
    if (!home.empty()) {
        return home / "Pictures" / "botyarapix";
    }
    const fs::path temp = tempDirectory();
    // No home and no temp dir: return empty instead of "." — callers report
    // an explicit error rather than silently writing into the working directory.
    return temp.empty() ? fs::path{} : temp / "botyarapix-output";
}

fs::path expandUser(const fs::path& path) {
    const fs::path home = homeDirectory();
    if (home.empty()) {
        return path;
    }
    using String = fs::path::string_type;
    const String text = path.native();
    if (text == String(1, static_cast<fs::path::value_type>('~'))) {
        return home;
    }
    if (text.size() >= 2 && text[0] == static_cast<fs::path::value_type>('~') &&
        (text[1] == static_cast<fs::path::value_type>('/') ||
         text[1] == static_cast<fs::path::value_type>('\\'))) {
        return home / fs::path(text.substr(2));
    }
    return path;
}

std::string toUtf8(const fs::path& path) {
#if defined(_WIN32)
    // In C++17, path::u8string() already returns UTF-8 as std::string.
    return path.u8string();
#else
    return path.string();
#endif
}

}  // namespace bp::platform
