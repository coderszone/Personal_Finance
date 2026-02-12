
import os
from dotenv import load_dotenv

load_dotenv()

# Promotion Logic Settings
# Minimum number of tokens to stop trimming the description at.
# Defaults to 4 if not set.
PROMOTE_MIN_TOKENS = int(os.getenv("PROMOTE_MIN_TOKENS", "1"))
