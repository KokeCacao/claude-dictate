CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra
PACKAGES = x11 xi xtst xres glib-2.0

build/desktop.so: native/desktop.c
	mkdir -p build
	$(CC) $(CFLAGS) -fPIC -shared -o $@ $< $(shell pkg-config --cflags --libs $(PACKAGES))

check: build/desktop.so
	/usr/bin/python3 -m unittest discover -s tests -v

.PHONY: check
