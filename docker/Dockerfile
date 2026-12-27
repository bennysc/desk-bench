# syntax=docker/dockerfile:1
# CADCraft at the pinned commit, plus the virtual-screen tools the harness needs.
FROM ubuntu:24.04 AS build
ENV DEBIAN_FRONTEND=noninteractive CARGO_HOME=/cargo RUSTUP_HOME=/rustup PATH=/cargo/bin:/usr/local/bin:/usr/bin:/bin
RUN apt-get update && apt-get install -y --no-install-recommends build-essential ca-certificates curl git pkg-config cmake clang \
      libx11-dev libx11-xcb-dev libxcursor-dev libxi-dev libxrandr-dev libxkbcommon-dev libxkbcommon-x11-dev libwayland-dev \
      libfontconfig-dev libudev-dev libssl-dev libdbus-1-dev && rm -rf /var/lib/apt/lists/*
ARG RUST_VERSION=1.95.0
RUN curl -fsSL https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain ${RUST_VERSION}
ARG CADCRAFT_REPO=https://github.com/storytold/cadcraft
ARG CADCRAFT_REV=541382b6cf770fe28994e86f5edaa30f9251b9b3
WORKDIR /src
RUN git init -q . && git remote add origin ${CADCRAFT_REPO} && git fetch -q --depth 1 origin ${CADCRAFT_REV} && git checkout -q FETCH_HEAD
# Our only changes to the app. Off unless CADCRAFT_CONTROLS_ONLY=1 or CADCRAFT_BY_HAND=1.
COPY docker/patches /patches
RUN git apply --verbose /patches/*.patch
# Debug profile, as in the original slice. Debug info is off only to make the build faster and smaller.
ENV CARGO_PROFILE_DEV_DEBUG=0 CARGO_INCREMENTAL=0
RUN --mount=type=cache,target=/cargo/registry --mount=type=cache,target=/cargo/git --mount=type=cache,target=/src/target \
    cargo build --locked -j 14 -p cadcraft -p cadcraft-cli && mkdir -p /opt/cadcraft && cp target/debug/cadcraft target/debug/cadcraft-cli /opt/cadcraft/

FROM ubuntu:24.04 AS tools
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends python3 xvfb openbox xdotool x11-utils x11-xserver-utils imagemagick wmctrl procps \
      mesa-vulkan-drivers libxkbcommon-x11-0 libx11-xcb1 libxcursor1 libxi6 libxrandr2 libfontconfig1 fonts-dejavu-core ca-certificates \
    && rm -rf /var/lib/apt/lists/*

FROM tools AS app
COPY --from=build /opt/cadcraft /opt/cadcraft
ENV CADCRAFT_BIN_DIR=/opt/cadcraft PYTHONUNBUFFERED=1
WORKDIR /bench

# SolidCraft as released, pinned by checksum. Its usage statistics are switched off, and the container has no network anyway.
FROM tools AS solidcraft
ADD --checksum=sha256:8f477fa8fbd3a3c5d46bf9e7d654323d6bd535a19412034d70fe9ee032d7d131 \
    https://github.com/tangency-labs/solidcraft/releases/download/v0.73.0/solidcraft-0.73.0-linux-x86_64.tar.gz /tmp/app.tar.gz
RUN mkdir -p /opt/solidcraft && tar -xzf /tmp/app.tar.gz -C /opt/solidcraft && rm /tmp/app.tar.gz && find /opt/solidcraft -maxdepth 2 | head -20
ENV DO_NOT_TRACK=1 PYTHONUNBUFFERED=1
WORKDIR /bench

# MaterialCraft as released, pinned by checksum.
FROM tools AS materialcraft
ADD --checksum=sha256:f7a3edc749fb650e0504d7256019d9f54fb9f626b420f29c94b8f8225ff03f39 \
    https://github.com/storytold/materialcraft/releases/download/v0.5.0/materialcraft-0.5.0-linux-x86_64.tar.gz /tmp/app.tar.gz
RUN mkdir -p /opt/materialcraft && tar -xzf /tmp/app.tar.gz -C /opt/materialcraft --strip-components=1 && rm /tmp/app.tar.gz && ls /opt/materialcraft/bin
ENV DO_NOT_TRACK=1 PYTHONUNBUFFERED=1
WORKDIR /bench

# RustGIS as released, pinned by checksum.
FROM tools AS rustgis
ADD --checksum=sha256:2dca1dfc857b5eb3725e591ebb9f4ed2a8a78a1860b0e752051868fc1d065723 \
    https://github.com/opengeos/RustGIS/releases/download/v0.12.0/RustGIS-0.12.0-linux-x86_64.tar.gz /tmp/app.tar.gz
RUN mkdir -p /opt/rustgis && tar -xzf /tmp/app.tar.gz -C /opt/rustgis && F=$(find /opt/rustgis -name rustgis-cli) && D=$(dirname $F) \
    && { [ "$D" = /opt/rustgis ] || mv $D/* /opt/rustgis/; } && rm /tmp/app.tar.gz && ls /opt/rustgis
ENV PYTHONUNBUFFERED=1
WORKDIR /bench

FROM tools AS qgis-shim
RUN apt-get update && apt-get install -y --no-install-recommends g++ libqgis-dev && rm -rf /var/lib/apt/lists/*
COPY docker/qgis/no-programs.cpp /tmp/
RUN g++ -std=c++17 -O2 -shared -fPIC $(find /usr/include -type d \( -name qgis -o -path "*/qt5" -o -path "*/qt5/Qt*" -prune \) -printf "-I%p ") \
    /tmp/no-programs.cpp -o /no-programs.so

# QGIS from Ubuntu, which keeps 3.34 for as long as it supports 24.04.
FROM tools AS qgis
RUN apt-get update && apt-get install -y --no-install-recommends qgis python3-qgis fonts-open-sans && rm -rf /var/lib/apt/lists/* && dpkg-query -W qgis
COPY --from=qgis-shim /no-programs.so /opt/no-programs.so
ENV PYTHONUNBUFFERED=1
WORKDIR /bench

# QCAD's open-source edition, built from source because its downloads carry add-ons on a trial licence. 3.33.1 is the last
# version whose script bindings are all in this repository.
FROM ubuntu:24.04 AS qcad-build
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends build-essential git ca-certificates qtbase5-dev qtbase5-private-dev \
      qttools5-dev qttools5-dev-tools libqt5svg5-dev libqt5opengl5-dev qtscript5-dev libqt5xmlpatterns5-dev libgl1-mesa-dev \
      libglu1-mesa-dev libdbus-1-dev libfontconfig1-dev && rm -rf /var/lib/apt/lists/*
ARG QCAD_REV=897079c2d11aaa0869f839a6cf5df8a937dbddbe
WORKDIR /src/qcad
RUN git init -q . && git remote add origin https://github.com/qcad/qcad.git && git fetch -q --depth 1 origin ${QCAD_REV} && git checkout -q FETCH_HEAD
# Our only change to the app. Off unless QCAD_CONTROLS_ONLY is set.
COPY docker/qcad/controls-only.patch /patches/
RUN git apply --verbose /patches/controls-only.patch
# The bindings are the same for every Qt 5.15, but the build looks for a folder named after the exact version.
RUN cd src/3rdparty && V=$(qmake -query QT_VERSION) && D=$(ls -d qt-labs-qtscriptgenerator-5.15.* | sort -V | tail -1) && cp -r $D qt-labs-qtscriptgenerator-$V \
    && mv qt-labs-qtscriptgenerator-$V/$D.pro qt-labs-qtscriptgenerator-$V/qt-labs-qtscriptgenerator-$V.pro
RUN qmake -r CONFIG+=release && make -j8 release > /tmp/make.log 2>&1 || (tail -40 /tmp/make.log; exit 1)
RUN mkdir -p /opt/qcad && cp -r release plugins scripts fonts patterns linetypes libraries themes ts gpl-3.0*.txt LICENSE.txt /opt/qcad/ && rm -f /opt/qcad/release/*.a

FROM tools AS qcad
RUN apt-get update && apt-get install -y --no-install-recommends libqt5widgets5t64 libqt5printsupport5t64 libqt5svg5 libqt5opengl5t64 libqt5script5 \
      libqt5scripttools5 libqt5xml5t64 libqt5xmlpatterns5 libqt5sql5t64 libqt5sql5-sqlite libqt5network5t64 libqt5help5 libqt5designer5 libqt5concurrent5t64 \
      libglu1-mesa && rm -rf /var/lib/apt/lists/*
COPY --from=qcad-build /opt/qcad /opt/qcad
ENV PYTHONUNBUFFERED=1
WORKDIR /bench

# Heavier image, only for the Windows-style and Mac-style desktop tests.
FROM app AS desktops
RUN apt-get update && apt-get install -y --no-install-recommends kwin-x11 plasma-desktop plasma-workspace breeze dbus-x11 xfwm4 xfce4-panel xfdesktop4 xfconf plank arc-theme \
    && rm -rf /var/lib/apt/lists/*
