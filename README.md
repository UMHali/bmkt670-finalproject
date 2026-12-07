# Los Angeles Angels Home Game Duration Prediction

## Business Question
How many minutes should Los Angeles Angels game-day operations expect an upcoming home game at Angel Stadium to last?

## Target Variable
`duration_minutes`: game duration in minutes.

## Prediction Unit
One row in my ML feature table = one Los Angeles Angels home game.

## Data Sources
| Source | What it provides | Access |
|---|---|---|
| Retrosheet | Game information including date, opponent, start time, scores, and game duration | Manual CSV download from https://www.retrosheet.org/downloads/csvteams.html, downloaded October 6, 2026. Selected the Angels team download and saved `gameinfo.csv` unchanged in `data/manual/retrosheet/`. |
| Baseball Savant / Statcast | Pitch-level Angels home-game data used for historical game pace measures | Manual CSV downloads from https://baseballsavant.mlb.com/statcast_search, downloaded October 13, 2026. Filters: Player Type = Batter; Season Type = Regular Season; Team = LAA; Home or Away = Home; Group By = Player & Event; one season selected per file. Saved unchanged as `data/manual/statcast/laa_home_2023.csv`, `data/manual/statcast/laa_home_2024.csv`, and `data/manual/statcast/laa_home_2025.csv`. |
| Meteostat | Historical hourly temperature, precipitation, and wind at Angel Stadium | API using `etl/extract_weather.py`; raw JSON responses saved in `data/raw/meteostat/`. |

## Data Window and Features
This project uses the 2023–2025 regular seasons. I left out pre-2023 games because the pitch clock began in 2023, so earlier game durations were produced under a different timing environment. The time split is 2023 = train, 2024 = validate, and 2025 = test.

The historical data contains 243 Angels home games. The ML feature table contains 242 rows because the first 2023 home game has no earlier post-pitch-clock home-game history for the rolling features. Rolling features use only earlier games, so the current game's results are not included in its own predictors.

Statcast is stored as one file per season. Angels plate appearances are used as a historical game-pacing measure. Delivered-pitch totals are not used because automatic ball and automatic strike records make that count unclear. Team abbreviations are standardized across sources, and the four doubleheaders are matched to the correct game IDs.

Weather is matched to the nearest local hourly observation within 30 minutes of the game start time. No selected game weather rows are missing. Missing-data decisions are documented in `docs/missing_data.md`, and field sources and definitions are documented in `docs/field_sources.md`.

## Modeling Results
The prediction target is duration_minutes. Model performance is measured using mean absolute error (MAE), which shows how many minutes the predictions are off from the actual game duration on average.

The data is split by season:
- 2023: training data, 80 rows
- 2024: validation data, 81 rows
- 2025: test data, 81 rows

The first 2023 Angels home game is retained in the historical tables but excluded from the machine learning table because no earlier post-pitch-clock Angels home-game history exists for the rolling features.

Three regression models were compared with a baseline using the validation data:
| Model | Validation MAE |
|---|---|
| Baseline | 13.44 minutes |
| Linear Regression | 17.65 minutes |
| KNN Regression | 16.51 minutes |
| Decision Tree Regression | 30.05 minutes |

KNN Regression had the lowest validation MAE among the three predictive models and was selected before the test data was evaluated. Its test MAE was 16.02 minutes which was close to its validation MAE of 16.51 minutes.

The baseline still performed better than all three predictive models. This indicates that the current features and amount of training history did not improve prediction accuracy beyond using the average training game duration.

Standardized Linear Regression coefficients were used for interpretation. Game timing variables had the largest coefficient magnitudes followed by recent average game duration and recent scoring. These relationships are used for interpretation only and do not establish causation.

The selected KNN model writes predictions for all 242 machine learning rows to the PostgreSQL model_predictions table.

## How to Run
### 1. Prerequisites

- Python 3.13
- PostgreSQL 18
- Git
- Meteostat API key
- OpenAI API key

### 2. Clone the Repository
Clone the GitHub repository:
```bash
git clone https://github.com/UMHali/bmkt670-finalproject.git
cd bmkt670-finalproject
```
Open the project folder in Visual Studio Code or a terminal. Run all remaining commands from the main project folder.

### 3. Create a Virtual Environment
Create a virtual environment:
`python -m venv .venv`

Activate the virtual environment on macOS:
`source .venv/bin/activate`

Install the required packages:
`python -m pip install -r requirements.txt`

### 4. Set Up PostgreSQL
Make sure PostgreSQL is installed and running. Using pgAdmin or PostgreSQL, create an empty database named `angels_game_duration`.

### 5. Set Up API Keys
**Meteostat API**
1. Go to https://rapidapi.com/meteostat/api/meteostat.
2. Create a RapidAPI account or sign in.
3. Subscribe to the Meteostat Basic plan.
4. Locate and copy your `X-RapidAPI-Key`.
5. Use this key for the `METEOSTAT_API_KEY` variable in your `.env` file.

**OpenAI API**
1. Go to https://platform.openai.com/api-keys.
2. Sign in or create an OpenAI API account.
3. Create a new secret API key.
4. Use this key for the `OPENAI_API_KEY` variable in your `.env` file.

### 6. Configure Environment Variables
Create a copy of `.env.example` named `.env` in the main project folder.
Fill in the following variables with your own database connection information and API keys:
```
DB_HOST=localhost
DB_PORT=5432
DB_NAME=angels_game_duration
DB_USER=postgres
DB_PASSWORD=
OPENAI_API_KEY=
METEOSTAT_API_KEY=
```

### 7. Run the Pipeline
Run:
`python run_pipeline.py`

The pipeline validates the source data, extracts weather data, transforms and loads the database tables, runs quality checks, trains the models, saves the selected KNN model, and generates the AI summaries.

A successful run ends with `Pipeline finished.`

The pipeline rebuilds its database tables, so use a database dedicated to this project.

If the AI script stops because of an API rate limit, previously saved summary batches are retained. Once API capacity is available, run `python ai/generate_summaries.py` to generate the remaining summaries without rebuilding the database.

### 8. Verify the Database
Run:
`python db_check.py`

### 9. Start the Dashboard
Run the full pipeline before opening the dashboard.
`streamlit run dashboard/app.py`

Open the local URL displayed in the terminal.

### Troubleshooting
On macOS, PostgreSQL library settings may conflict with PyArrow when Streamlit displays charts or tables. If an ImportError occurs with the message `Symbol not found: _iconv`, run the dashboard using:
```bash
env -u DYLD_LIBRARY_PATH streamlit run dashboard/app.py
```
If the same library conflict occurs when running the pipeline, use:
```bash
env -u DYLD_LIBRARY_PATH python run_pipeline.py
```
These commands temporarily remove the conflicting environment variable without permanently changing the computer's settings.

If an API request fails, check the API key, subscription, and available request limits before trying again.

### Clone Verification
On December 6, 2026, I cloned the repository into a new folder and followed the README using a new Python virtual environment and an empty PostgreSQL database.

The pipeline successfully downloaded all 37 Meteostat weather files, loaded 243 historical games and 242 machine learning rows, passed all data quality checks, and generated 81 AI summaries. The model results matched the original project, including the KNN test MAE of 16.02 minutes.

All three dashboard pages were tested successfully after using the macOS troubleshooting command documented above.

## Dashboard
The Streamlit dashboard reads live data from PostgreSQL rather than CSV files.

Page 1 shows what happened historically, including game duration over time and average duration for day and night games. Page 2 evaluates the KNN predictions against actual game durations, compares model error with the baseline, identifies the largest prediction misses, and displays AI-generated test-game summaries. Page 3 provides planning recommendations and an interactive tool that loads the saved KNN model and predicts the duration of an upcoming home game.

Run the full pipeline before starting the dashboard so the database tables, model predictions, saved model, and AI summaries are available.

## Project Structure

| File or Folder | Purpose |
|---|---|
| `README.md` | Project overview, data sources, and setup instructions |
| `requirements.txt` | Required Python packages |
| `.gitignore` | Excludes credentials, generated files, and temporary files |
| `.env.example` | Template for required environment variables |
| `data/manual/` | Original Retrosheet and Statcast CSV files |
| `data/raw/` | Meteostat API responses generated by the pipeline |
| `data/clean/` | Cleaned data generated during transformation |
| `docs/` | Dataflow diagram, field sources, missing data decisions, model report, dashboard notes, and figures |
| `etl/` | Data extraction, transformation, loading, and quality checks |
| `model/` | Model training, evaluation, and saved prediction model |
| `ai/` | AI generated test game summaries |
| `dashboard/` | Streamlit dashboard and future game prediction tool |
| `sql/schema.sql` | PostgreSQL table definitions |
| `db_check.py` | Database connection and table verification |
| `run_pipeline.py` | Runs the complete project pipeline in order |

The manual Retrosheet and Statcast source files are included in the repository. Weather files, cleaned data, and the saved model are generated when the pipeline runs.

## AI Usage
I used OpenAI Codex through Visual Studio Code as a coding agent for portions of this final project, including the Database Design & Setup work and the Transform, Load, ML Feature Table, and Data Quality work.

Codex helped create the initial source-check scripts for Retrosheet and Baseball Savant / Statcast. These scripts read the manually downloaded files, print row counts and column names, check that required fields are present, and validate the number of games represented in each season.

Codex helped create `etl/extract_weather.py` for the Meteostat API. The script reads the API key from the private `.env` file, requests hourly weather data in date ranges that follow the API request limit, saves the raw JSON responses in `data/raw/meteostat/`, and prints the number of weather rows returned.

Codex helped with the PostgreSQL syntax in `sql/schema.sql` using the database design and field decisions I provided. It also helped create the initial versions of `etl/transform.py`, `etl/load.py`, `etl/quality_checks.py`, and `run_pipeline.py`, as well as updates to `docs/field_sources.md` and `docs/missing_data.md`.

During source validation, Codex identified problems that required additional review, including the capped combined Statcast export, doubleheader matching, differences in team abbreviations, automatic ball and automatic strike records, and missing values in the raw weather data. I reviewed these findings and made the project decisions about how each issue should be handled.

I reviewed every AI-generated file and the code it contained. I revised code when it used approaches I had not learned or could not explain, and I changed it to use methods consistent with this course or other coursework I understand. I then ran and checked the final scripts and pipeline myself and reviewed the resulting row counts, missing values, joins, rolling features, database loads, and quality checks.

The final dashboard also uses the OpenAI API to generate short summaries of test game prediction results. The prompt sends only the game facts needed for the summary and instructs the model not to add unsupported causes or conclusions. The summaries are stored in the PostgreSQL ai_summaries table and displayed in the Streamlit dashboard.