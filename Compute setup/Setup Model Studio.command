#!/bin/zsh
cd -- "${0:A:h}"
./.venv/bin/python model_studio.py setup
printf '\n按回车关闭此窗口。'
read -r
