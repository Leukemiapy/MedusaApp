[app]
title = Medusa SNI Spoofer
package.name = medusaspoofer
package.domain = org.medusa
source.dir = .
source.include_exts = py
version = 0.1
requirements = python3,kivy,android
orientation = portrait
fullscreen = 0

android.permissions = INTERNET, ACCESS_NETWORK_STATE, FOREGROUND_SERVICE
android.api = 30
android.minapi = 21
android.ndk = 23b
android.sdk = 30
android.arch = arm64-v8a

[buildozer]
log_level = 2
warn_on_root = 1