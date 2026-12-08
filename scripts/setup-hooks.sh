#!/bin/bash
set -e
git config core.hooksPath hooks
chmod +x hooks/pre-commit
echo "Git hooks configured."