# The desktop the end-to-end tests run Ynote on: what the package depends
# on, a virtual X server with a window manager, and what the tests drive the
# app and read its results with. Built for each release tested:
#
#     docker build --build-arg BASE=ubuntu:26.04 -t ynote-e2e:26.04 tests/e2e
#     docker build --build-arg BASE=debian:12 -t ynote-e2e:debian-12 tests/e2e
ARG BASE=ubuntu:26.04
FROM ${BASE}
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
        python3 python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 \
        gir1.2-ayatanaappindicator3-0.1 \
        xvfb xauth openbox dbus dbus-x11 \
        at-spi2-core gir1.2-atspi-2.0 libatk-adaptor \
        ibus ibus-hangul ibus-gtk3 \
        python3-xlib python3-pytest \
        fonts-noto-core fonts-noto-cjk fonts-noto-color-emoji \
        fonts-dejavu-core \
        desktop-file-utils gtk-update-icon-cache \
    && rm -rf /var/lib/apt/lists/*
# Ubuntu's font, which its desktop has and Debian's has not.
RUN apt-get update -qq \
    && if apt-cache policy fonts-ubuntu | grep -q "Candidate: [0-9]"; then \
        apt-get install -y -qq --no-install-recommends fonts-ubuntu; fi \
    && rm -rf /var/lib/apt/lists/*
# A desktop's locale, as Ubuntu sets up: Pango picks fallback fonts by it,
# such as the Korean font for Hangul in a heading.
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends locales \
    && rm -rf /var/lib/apt/lists/* \
    && sed -i 's/^# *\(en_US.UTF-8\)/\1/' /etc/locale.gen && locale-gen
ENV LANG=en_US.UTF-8
# GNOME's window manager, headless with Xwayland, the tests' desktop
# (in_container.sh, gnome.py), and xprop to read what it did: python-xlib
# fails on a second display. xcompmgr composites the README pictures (tools/readme_screenshot.sh).
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends mutter xwayland x11-utils xcompmgr \
    && rm -rf /var/lib/apt/lists/*
# GNOME's settings, as Ubuntu's desktop sets them, for mutter (gnome.py).
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libglib2.0-bin \
    && rm -rf /var/lib/apt/lists/*
# zsh, for running a code block in the shell of a user of zsh (test_run.py).
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends zsh \
    && rm -rf /var/lib/apt/lists/*
# libfaketime, for moving Ynote's clock to the next day while it runs (test_app.py).
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends libfaketime \
    && rm -rf /var/lib/apt/lists/*
