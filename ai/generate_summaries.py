# --------------------------------------
# File: generate_summaries.py
# Author: Hali Evans
# Purpose: Generate plain-language summaries of game duration predictions.
# Created: November 28, 2026
# --------------------------------------

import os
import warnings

import pandas as pd
import psycopg2
from dotenv import load_dotenv
from openai import OpenAI, RateLimitError

load_dotenv()

warnings.filterwarnings(
    "ignore",
    message="pandas only supports SQLAlchemy"
)

connection = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)

test_games = pd.read_sql(
    """
    SELECT
        p.game_id,
        g.date_id,
        g.opponent_id,
        g.start_time,
        g.day_night,
        ml.temp_c,
        ml.precip_mm,
        ml.wind_speed_kmh,
        ml.rolling_avg_duration_prev5,
        ml.rolling_avg_total_runs_prev5,
        ml.rolling_avg_plate_appearances_prev5,
        ml.days_since_last_home_game,
        p.predicted,
        p.actual
    FROM model_predictions p
    JOIN fact_game g
        ON p.game_id = g.game_id
    JOIN ml_features_game_duration ml
        ON p.game_id = ml.game_id
    WHERE p.split = 'test'
    ORDER BY g.date_id, g.start_time;
    """,
    connection
)

existing_summaries = pd.read_sql(
    """
    SELECT game_id
    FROM ai_summaries;
    """,
    connection
)

connection.close()

existing_game_ids = set(
    existing_summaries["game_id"].tolist()
)

client = OpenAI()

save_connection = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)

cursor = save_connection.cursor()

generated_this_run = 0
total_input_tokens = 0
total_output_tokens = 0

for index, game in test_games.iterrows():
    if game["game_id"] in existing_game_ids:
        print(
            f"Already saved {index + 1} of {len(test_games)}: "
            f"{game['game_id']}"
        )
        continue

    prediction_miss = abs(
        game["actual"] - game["predicted"]
    )

    if game["predicted"] < game["actual"]:
        prediction_result = (
            f"The model underpredicted the game by "
            f"{prediction_miss:.1f} minutes."
        )
    elif game["predicted"] > game["actual"]:
        prediction_result = (
            f"The model overpredicted the game by "
            f"{prediction_miss:.1f} minutes."
        )
    else:
        prediction_result = (
            "The predicted and actual durations were the same."
        )

    prompt = f"""
You are writing for a Los Angeles Angels game-day operations manager.

Write 2-3 plain sentences summarizing this game-duration prediction.
State the predicted duration, actual duration, and prediction miss.
Then briefly describe relevant context from the facts provided.

Use only the facts below.
Do not add information, causes, records, or conclusions that are not
directly supported by these facts.
Do not claim that weather or recent game history caused the game duration.

Game date: {game["date_id"]}
Opponent: {game["opponent_id"]}
Start time: {game["start_time"]}
Day or night: {game["day_night"]}
Temperature: {game["temp_c"]} C
Precipitation: {game["precip_mm"]} mm
Wind speed: {game["wind_speed_kmh"]} km/h
Previous 5-game average duration: {game["rolling_avg_duration_prev5"]:.1f} minutes
Previous 5-game average total runs: {game["rolling_avg_total_runs_prev5"]:.1f}
Previous 5-game average Angels plate appearances: {game["rolling_avg_plate_appearances_prev5"]:.1f}
Days since last Angels home game: {game["days_since_last_home_game"]}
Predicted duration: {game["predicted"]:.1f} minutes
Actual duration: {game["actual"]:.0f} minutes
Prediction comparison: {prediction_result}
"""

    try:
        response = client.responses.create(
            model="gpt-6-luna",
            reasoning={"effort": "none"},
            input=prompt,
            max_output_tokens=160
        )
    except RateLimitError:
        print()
        print("OpenAI rate limit reached.")
        print(
            "All summaries generated before the limit "
            "have been saved."
        )
        break

    summary = response.output_text.strip()

    cursor.execute(
        """
        INSERT INTO ai_summaries (
            game_id,
            summary
        )
        VALUES (%s, %s);
        """,
        (
            game["game_id"],
            summary
        )
    )

    save_connection.commit()

    existing_game_ids.add(
        game["game_id"]
    )

    generated_this_run += 1

    total_input_tokens += (
        response.usage.input_tokens
    )

    total_output_tokens += (
        response.usage.output_tokens
    )

    print(
        f"Generated and saved {index + 1} of "
        f"{len(test_games)}: {game['game_id']}"
    )

cursor.execute(
    """
    SELECT COUNT(*)
    FROM ai_summaries;
    """
)

saved_total = cursor.fetchone()[0]

estimated_cost_this_run = (
    (total_input_tokens / 1000000) * 0.10
    + (total_output_tokens / 1000000) * 0.50
)

print()
print(
    f"New summaries generated this run: "
    f"{generated_this_run}"
)

print(
    f"Summaries currently saved: "
    f"{saved_total} of {len(test_games)}"
)

print(
    f"Input tokens this run: "
    f"{total_input_tokens}"
)

print(
    f"Output tokens this run: "
    f"{total_output_tokens}"
)

print(
    f"Estimated cost this run: "
    f"${estimated_cost_this_run:.4f}"
)

if generated_this_run > 0:
    estimated_full_cost = (
        estimated_cost_this_run
        / generated_this_run
        * len(test_games)
    )

    print(
        f"Estimated cost for 81 summaries: "
        f"${estimated_full_cost:.4f}"
    )

if saved_total == len(test_games):
    check_positions = [
        0,
        len(test_games) // 2,
        len(test_games) - 1
    ]

    print()
    print("Three summaries to check:")

    for position in check_positions:
        game = test_games.iloc[position]

        cursor.execute(
            """
            SELECT summary
            FROM ai_summaries
            WHERE game_id = %s;
            """,
            (
                game["game_id"],
            )
        )

        summary = cursor.fetchone()[0]

        print()
        print(
            f"Game ID: {game['game_id']}"
        )
        print(
            f"Opponent: {game['opponent_id']}"
        )
        print(
            f"Predicted: "
            f"{game['predicted']:.1f} minutes"
        )
        print(
            f"Actual: "
            f"{game['actual']:.0f} minutes"
        )
        print(
            f"Summary: {summary}"
        )

cursor.close()
save_connection.close()