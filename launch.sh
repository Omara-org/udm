#!/bin/bash

hypercorn udm:app --bind 127.0.0.1:8080 --reload --log-level debug --access-logfile -
