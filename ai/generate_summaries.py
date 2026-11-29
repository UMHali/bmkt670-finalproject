# --------------------------------------
# File: generate_summaries.py
# Author: Hali Evans
# Purpose: Generate summaries of game duration predictions.
# Created: November 28, 2026
# --------------------------------------

import json
import os
import sys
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

remaining_games = test_games[
    ~test_games["game_id"].isin(existing_game_ids)
].reset_index(drop=True)

client = OpenAI()

save_connection = psycopg2.connect(
    host=os.getenv("DB_HOST"),
    port=os.getenv("DB_PORT"),
    dbname=os.getenv("DB_NAME"),
    user=os.getenv("DB_USER"),
    password=os.getenv("DB_PASSWORD")
)

cursor = save_connection.cursor()

batch_size = 10
generated_this_run = 0
requests_this_run = 0
total_input_tokens = 0
total_output_tokens = 0

for start in range(0, len(remaining_games), batch_size):
    batch = remaining_games.iloc[
        start:start + batch_size
    ]

    game_details = []

    for index, game in batch.iterrows():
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

        game_details.append(
            f"""
Game ID: {game["game_id"]}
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
        )

    prompt = f"""
You are writing for a Los Angeles Angels game-day operations manager.

For every game below, write a 2-3 sentence plain-language summary.
State the predicted duration, actual duration, and prediction miss.
Then briefly describe relevant context from the facts provided.

Use only the supplied facts.
Do not add information, causes, records, or conclusions that are not
directly supported by the facts.
Do not claim that weather or recent game history caused the game duration.
Return exactly one summary for every supplied game.

{"".join(game_details)}
"""

    try:
        response = client.responses.create(
            model="gpt-6-luna",
            reasoning={"effort": "none"},
            input=prompt,
            max_output_tokens=3000,
            text={
                "format": {
                    "type": "json_schema",
                    "name": "game_summaries",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "summaries": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "game_id": {
                                            "type": "string"
                                        },
                                        "summary": {
                                            "type": "string"
                                        }
                                    },
                                    "required": [
                                        "game_id",
                                        "summary"
                                    ],
                                    "additionalProperties": False
                                }
                            }
                        },
                        "required": [
                            "summaries"
                        ],
                        "additionalProperties": False
                    }
                }
            }
        )
    except RateLimitError:
        print()
        print("OpenAI rate limit reached.")
        print(
            "Summaries from completed batches "
            "have been saved."
        )
        break

    result = json.loads(
        response.output_text
    )

    batch_summaries = result[
        "summaries"
    ]

    expected_ids = set(
        batch["game_id"].tolist()
    )

    returned_ids = set(
        item["game_id"]
        for item in batch_summaries
    )

    if (
        returned_ids != expected_ids
        or len(batch_summaries) != len(batch)
    ):
        print(
            "The AI response did not return exactly "
            "one summary for every game."
        )

        cursor.close()
        save_connection.close()
        sys.exit(1)

    for item in batch_summaries:
        cursor.execute(
            """
            INSERT INTO ai_summaries (
                game_id,
                summary
            )
            VALUES (%s, %s);
            """,
            (
                item["game_id"],
                item["summary"]
            )
        )

    save_connection.commit()

    generated_this_run += len(
        batch_summaries
    )

    requests_this_run += 1

    total_input_tokens += (
        response.usage.input_tokens
    )

    total_output_tokens += (
        response.usage.output_tokens
    )

    print(
        f"Generated and saved "
        f"{generated_this_run} summaries "
        f"using {requests_this_run} API requests."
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
    f"API requests this run: "
    f"{requests_this_run}"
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

if saved_total != len(test_games):
    print()
    print(
        "AI summaries are incomplete. "
        "Run the script again before using the dashboard."
    )

    cursor.close()
    save_connection.close()
    sys.exit(1)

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