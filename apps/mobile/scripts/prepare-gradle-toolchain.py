from pathlib import Path
import re
import sys


settings = Path(__file__).parents[1] / "node_modules/@react-native/gradle-plugin/settings.gradle.kts"
if not settings.is_file():
    sys.exit(f"React Native Gradle settings file is missing: {settings}")

source = settings.read_text(encoding="utf-8")
plugin = re.compile(
    r'^plugins \{ id\("org\.gradle\.toolchains\.foojay-resolver-convention"\)'
    r'\.version\("1\.0\.0"\) \}$',
    re.MULTILINE,
)
if len(plugin.findall(source)) != 1:
    sys.exit("Expected exactly one pinned Foojay resolver declaration in React Native Gradle settings")

replacement = "// CI installs the required JDK 17 directly; no toolchain download resolver is needed."
settings.write_text(plugin.sub(replacement, source), encoding="utf-8")
print("Using CI's preinstalled JDK 17 for the React Native Gradle plugin.")
