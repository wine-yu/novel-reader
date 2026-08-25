[app]
title = 小说阅读器
package.name = novelreader
package.domain = org.novelreader
source.dir = .
source.include_exts = py,kv,json,ini,md
version = 1.1.0
requirements = python3,kivy==2.3.0
orientation = portrait
fullscreen = 0
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.sdk = 24
android.ndk = 25b
android.archs = arm64-v8a,armeabi-v7a
android.buildtools = 33.0.0
p4a.branch = master
presplash.filename = %(source.dir)s/data/presplash.png
icon.filename = %(source.dir)s/data/icon.png

[buildozer]
log_level = 2
warn_on_root = 1
