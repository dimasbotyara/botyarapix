// botyarapix — core/PlatformPaths.hpp
// Кроссплатформенные пути: конфиг и папка сохранения по умолчанию.
#pragma once

#include <filesystem>
#include <string>

namespace bp::platform {

namespace fs = std::filesystem;

/// Домашний каталог пользователя (HOME / USERPROFILE). Может быть пустым.
/// Относительные значения окружения игнорируются: возвращается только
/// абсолютный путь, иначе — пустой (чтобы не получить cwd-относительные пути).
fs::path homeDirectory();

/// Каталог для конфигов:
///   Linux:   $XDG_CONFIG_HOME/botyarapix  или  ~/.config/botyarapix
///   macOS:   ~/Library/Application Support/botyarapix
///   Windows: %APPDATA%\botyarapix
/// Никогда не возвращает путь внутри текущей папки или дерева проекта:
/// если домашний каталог недоступен, используется системная временная папка,
/// а если и её нет — пустой путь (вызывающий код сообщает об ошибке).
fs::path configDirectory();

/// Полный путь к config.json.
fs::path configFile();

/// Папка сохранения картинок по умолчанию: <домашний каталог>/Pictures/botyarapix.
/// Если домашний каталог недоступен, используется системная временная папка,
/// иначе — пустой путь (не ".", чтобы не писать в текущую папку).
fs::path defaultOutputDirectory();

/// Разворачивает ведущий "~" в домашний каталог и нормализует путь.
fs::path expandUser(const fs::path& path);

/// Строка пути в UTF-8 (для логов и JSON на Windows).
std::string toUtf8(const fs::path& path);

}  // namespace bp::platform
