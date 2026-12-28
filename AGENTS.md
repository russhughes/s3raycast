# s3raycast

- At the start of every session, check for NOTES/AGENTS.md in the project root. Read and follow it before doing project work if present.
- This project is a MicroPython C user module for ESP32-S3. Keep the module in src/ with src/micropython.cmake as its build entry point. Keep examples in raycast_examples/ and documentation in docs/.
- Keep development plans, temporary files, experiments, tests, logs, and build products under NOTES/. Never commit NOTES/ or force-add ignored files.
- Use Google-style docstrings for Python functions and methods, including test helpers.
- Keep changes local to this project. Treat sibling MicroPython and s3lcd sources as dependencies.
- Build after changes to C or build configuration. When deployment is in scope, verify the target, flash the matching application, run on-device tests, and iterate on failures. Report the build, flash and test results separately.
- Never erase flash, repartition, or overwrite device files without explicit permission. If local instructions are missing, establish the board identity and layout before deployment.
