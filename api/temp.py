import os
print("Working dir:", os.getcwd())
print("Expected dir:", temp_dir)
print("Available files:", list(temp_dir.iterdir()))