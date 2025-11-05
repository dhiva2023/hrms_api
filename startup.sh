#!/bin/bash
cd /var/www/vhosts/yenerp.com/api/hrmsapi/app
nohup uvicorn hrmsapi:app --port 8017 --reload > /dev/null 2>&1 &
#nohup uvicorn main:app --host 127.0.0.1 --port 8080 --reload > /dev/null 2>&1 &


