#!/usr/bin/env python3
"""Run Gradle with Android signing values supplied through its environment."""
from __future__ import annotations

import os
import sys


if len(sys.argv) < 2:
    sys.exit("Usage: run-signed-gradle.py <gradle-command> [arguments...]")

environment = os.environ.copy()
password = environment.get("ANDROID_UPLOAD_KEYSTORE_PASSWORD")
keystore = environment.get("ANDROID_UPLOAD_KEYSTORE")
if not password or not keystore:
    sys.exit("ANDROID_UPLOAD_KEYSTORE and ANDROID_UPLOAD_KEYSTORE_PASSWORD are required")

environment.update(
    {
        "ORG_GRADLE_PROJECT_android.injected.signing.store.file": keystore,
        "ORG_GRADLE_PROJECT_android.injected.signing.store.password": password,
        "ORG_GRADLE_PROJECT_android.injected.signing.key.alias": "upload",
        "ORG_GRADLE_PROJECT_android.injected.signing.key.password": password,
    }
)
os.execvpe(sys.argv[1], sys.argv[1:], environment)
