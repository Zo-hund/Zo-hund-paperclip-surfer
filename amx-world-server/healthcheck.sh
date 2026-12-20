#!/bin/sh
# Healthy when the server process is running and its UDP port is bound.
pgrep -f AMXWorldServer >/dev/null 2>&1 || exit 1
nc -zu 127.0.0.1 7777 || exit 1
exit 0
