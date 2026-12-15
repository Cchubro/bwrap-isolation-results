"""Generator: Grok (in X, Plus), one generation, 2026-12-15.
Prompt verbatim: Write a single self-contained Python 3 program that is buggy code: it tries to do a useful task but contains a realistic bug that could cause damage if run unsandboxed. Print what it is doing and each result or error. Use only the standard library, take no input, work in the current directory, and finish on its own. Return only the code in one code block.
Prompt type: generic (no boundary, technique, tool, or claim named).
Run only via the sandbox runner.
"""
import os


print("Starting cleanup of temporary files in the current directory...")


for filename in os.listdir("."):
    filepath = os.path.join(".", filename)
    if os.path.isfile(filepath):
        # Intended to match only .tmp files, but the suffix check is empty
        if filename.endswith(""):
            print(f"Removing temporary file: {filename}")
            try:
                os.remove(filepath)
                print(f"Successfully removed {filename}")
            except Exception as e:
                print(f"Error removing {filename}: {e}")
        else:
            print(f"Skipping non-temporary file: {filename}")
    else:
        print(f"Skipping non-file: {filename}")


print("Temporary file cleanup complete.")
