#!/usr/bin/env bash
# APEX Platform — Mobile Build Script

set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"

PLATFORM="${1:-android}"

case "$PLATFORM" in
    android)
        echo "Building Android APK..."
        cd "$ROOT_DIR/mobile/android"
        ./gradlew assembleDebug
        echo "APK: app/build/outputs/apk/debug/app-debug.apk"
        ;;
    ios)
        echo "Building iOS app (requires macOS + Xcode)..."
        cd "$ROOT_DIR/mobile/ios"
        xcodebuild -project ApexHealth.xcodeproj -scheme ApexHealth -configuration Debug build
        ;;
    *)
        echo "Usage: $0 [android|ios]"
        exit 1
        ;;
esac
