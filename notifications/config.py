"""Settings for the Notifications module (all optional, read from environment variables / .env)."""
import os

# Which job sources to query, comma separated. Order = priority.
#   adzuna     real postings for India (needs ADZUNA_APP_ID + ADZUNA_APP_KEY, free key at developer.adzuna.com)
#   arbeitnow  public JSON job feed, no key
#   remoteok   public JSON remote-jobs feed, no key (please keep the attribution shown on the page)
PROVIDERS = [p.strip().lower() for p in os.getenv("CAREERCAST_JOB_PROVIDERS", "adzuna,remoteok,arbeitnow").split(",") if p.strip()]
ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "")
ADZUNA_COUNTRY = os.getenv("ADZUNA_COUNTRY", "in")

CHECK_INTERVAL_MIN = int(os.getenv("CAREERCAST_NOTIFY_INTERVAL_MIN", "30"))   # background check cadence
PAGE_REFRESH_MIN = 15          # opening the Notifications page re-checks in the background if the last check is older than this
MAX_JOB_AGE_DAYS = 14          # ignore postings older than this
MAX_PER_CAREER = 3             # at most this many new alerts per recommended career per check
MAX_PER_CHECK = 12             # and at most this many in total per check
TOP_CAREERS = 5                # how many of the user's top recommendations are watched
HTTP_TIMEOUT_S = 8
FEED_CACHE_S = 600             # feed providers are fetched at most once per 10 minutes for all users
