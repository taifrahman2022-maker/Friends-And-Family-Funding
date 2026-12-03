Run `flask --app wsgi db init` once you need schema migrations after the first setup,
then `flask --app wsgi db stamp head` so the existing tables are treated as the baseline.
