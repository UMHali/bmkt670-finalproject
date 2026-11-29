# --------------------------------------
# File: app.py
# Author: Hali Evans
# Purpose: Display the Los Angeles Angels home game duration dashboard.
# Created: November 28, 2026
# --------------------------------------

import os
import warnings

import joblib
import pandas as pd
import psycopg2
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

model_bundle = joblib.load(
    "model/game_duration_model.joblib"
)

prediction_model = model_bundle["model"]
prediction_scaler = model_bundle["scaler"]
prediction_features = model_bundle["feature_columns"]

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

history = pd.read_sql(
    """
    SELECT
        g.game_id,
        g.date_id,
        d.season,
        g.opponent_id,
        g.start_time,
        g.day_night,
        g.home_runs,
        g.away_runs,
        g.duration_minutes
    FROM fact_game g
    JOIN dim_date d
        ON g.date_id = d.date_id
    ORDER BY g.date_id, g.start_time;
    """,
    connection
)

predictions = pd.read_sql(
    """
    SELECT
        p.game_id,
        g.date_id,
        d.season,
        g.opponent_id,
        p.split,
        p.actual,
        p.predicted,
        p.error,
        ABS(p.error) AS absolute_error,
        p.model_name
    FROM model_predictions p
    JOIN fact_game g
        ON p.game_id = g.game_id
    JOIN dim_date d
        ON g.date_id = d.date_id
    WHERE p.split IN ('validate', 'test')
    ORDER BY g.date_id;
    """,
    connection
)

training_target = pd.read_sql(
    """
    SELECT duration_minutes
    FROM ml_features_game_duration
    WHERE split = 'train';
    """,
    connection
)

ai_summaries = pd.read_sql(
    """
    SELECT
        a.game_id,
        g.date_id,
        g.opponent_id,
        p.predicted,
        p.actual,
        a.summary,
        a.created_at
    FROM ai_summaries a
    JOIN fact_game g
        ON a.game_id = g.game_id
    JOIN model_predictions p
        ON a.game_id = p.game_id
    ORDER BY g.date_id;
    """,
    connection
)

connection.close()

validate_predictions = predictions[
    predictions["split"] == "validate"
]

test_predictions = predictions[
    predictions["split"] == "test"
]

model_validate_mae = (
    validate_predictions["absolute_error"].mean()
)

model_test_mae = (
    test_predictions["absolute_error"].mean()
)

baseline_guess = (
    training_target["duration_minutes"].mean()
)

baseline_validate_mae = (
    validate_predictions["actual"] - baseline_guess
).abs().mean()

biggest_misses = predictions.copy()

biggest_misses["times_model_mae"] = (
    biggest_misses["absolute_error"] / model_test_mae
)

biggest_misses["unusual"] = (
    biggest_misses["absolute_error"] > (2 * model_test_mae)
)

biggest_misses = (
    biggest_misses
    .sort_values("absolute_error", ascending=False)
    .head(10)
)

biggest_misses["predicted"] = (
    biggest_misses["predicted"].round(1)
)

biggest_misses["absolute_error"] = (
    biggest_misses["absolute_error"].round(1)
)

biggest_misses["times_model_mae"] = (
    biggest_misses["times_model_mae"].round(2)
)

st.title("Los Angeles Angels Home Game Duration Dashboard")

st.write(
    "This dashboard helps game-day operations understand historical game "
    "duration, prediction accuracy, and planning for upcoming home games."
)

page = st.sidebar.radio(
    "Dashboard page",
    [
        "1. What happened",
        "2. How good are the predictions",
        "3. What should we do"
    ]
)

if page == "1. What happened":
    st.header("What Happened")

    st.write(
        "What does the history show about Los Angeles Angels "
        "home-game duration?"
    )

    seasons = sorted(
        history["season"].unique().tolist()
    )

    selected_seasons = st.multiselect(
        "Select season",
        seasons,
        default=seasons
    )

    filtered_history = history[
        history["season"].isin(selected_seasons)
    ]

    st.write(
        f"Games shown: {len(filtered_history)}"
    )

    st.subheader("Game Duration Over Time")

    chart_data = filtered_history[
        ["date_id", "duration_minutes"]
    ].copy()

    chart_data["date_id"] = pd.to_datetime(
        chart_data["date_id"]
    )

    st.line_chart(
        chart_data,
        x="date_id",
        y="duration_minutes"
    )

    st.write(
        "This chart shows how the length of Angels home games "
        "changed across the selected season or seasons."
    )

    st.subheader("Average Game Duration by Day or Night")

    day_night_data = (
        filtered_history
        .groupby("day_night", as_index=False)["duration_minutes"]
        .mean()
    )

    day_night_data["duration_minutes"] = (
        day_night_data["duration_minutes"].round(1)
    )

    st.bar_chart(
        day_night_data,
        x="day_night",
        y="duration_minutes"
    )

    st.write(
        "This chart compares the average duration of Angels "
        "day games and night games for the selected season or seasons."
    )

    st.dataframe(
        day_night_data,
        hide_index=True
    )

elif page == "2. How good are the predictions":
    st.header("How Good Are the Predictions")

    st.write(
        "Can we trust the model, and where does it miss?"
    )

    st.write(
        f"Validation and test games shown: {len(predictions)}"
    )

    baseline_column, validate_column, test_column = st.columns(3)

    baseline_column.metric(
        "Baseline Validation MAE",
        f"{baseline_validate_mae:.2f} min"
    )

    validate_column.metric(
        "KNN Validation MAE",
        f"{model_validate_mae:.2f} min"
    )

    test_column.metric(
        "KNN Test MAE",
        f"{model_test_mae:.2f} min"
    )

    st.write(
        "Lower MAE is better. The KNN model performed similarly on "
        "validation and test data, but the baseline had the lower "
        "validation error."
    )

    st.subheader("Predicted vs. Actual Game Duration")

    st.scatter_chart(
        predictions,
        x="actual",
        y="predicted",
        x_label="Actual duration (minutes)",
        y_label="Predicted duration (minutes)"
    )

    st.write(
        "Each point is one validation or test game. Points closer to "
        "matching actual and predicted values represent more accurate "
        "predictions."
    )

    st.subheader("Biggest Prediction Misses")

    st.write(
        f"A miss is marked unusual when its absolute error is more than "
        f"twice the test MAE, or more than {2 * model_test_mae:.2f} minutes."
    )

    st.dataframe(
        biggest_misses[
            [
                "game_id",
                "date_id",
                "opponent_id",
                "split",
                "actual",
                "predicted",
                "absolute_error",
                "times_model_mae",
                "unusual"
            ]
        ],
        hide_index=True
    )

    st.write(
        "The largest miss was the April 19, 2025 game against San Francisco. "
        "The model predicted 173.4 minutes, but the game lasted only 120 "
        "minutes; the model knew the recent game history but could not know "
        "beforehand that this particular game would be a low-scoring 3–2 "
        "game, which may help explain why it finished much faster than predicted."
    )

    st.subheader("AI Prediction Summaries")

    if len(ai_summaries) == 0:
        st.write(
            "AI summaries have not been generated yet."
        )
    else:
        selected_game = st.selectbox(
            "Select a test game",
            ai_summaries["game_id"].tolist()
        )

        selected_summary = ai_summaries[
            ai_summaries["game_id"] == selected_game
        ].iloc[0]

        st.write(
            f"{selected_summary['date_id']} vs. "
            f"{selected_summary['opponent_id']}"
        )

        st.write(
            f"Predicted: {selected_summary['predicted']:.1f} minutes | "
            f"Actual: {selected_summary['actual']:.0f} minutes"
        )

        st.write(
            selected_summary["summary"]
        )

elif page == "3. What should we do":
    st.header("What Should We Do")

    st.write(
        "How much time should game-day operations plan "
        "for an upcoming Angels home game?"
    )

    st.subheader("Plan an Upcoming Home Game")

    st.write(
        "Enter information that would be available before an upcoming "
        "game to estimate how long the game may last."
    )

    month = st.number_input(
        "Game month",
        min_value=1,
        max_value=12,
        value=4,
        step=1
    )

    start_hour = st.number_input(
        "Start hour",
        min_value=0,
        max_value=23,
        value=18,
        step=1
    )

    is_weekend = st.checkbox(
        "Weekend game"
    )

    is_night = st.checkbox(
        "Night game",
        value=True
    )

    temp_c = st.number_input(
        "Forecast temperature (C)",
        value=20.0,
        step=1.0
    )

    precip_mm = st.number_input(
        "Forecast precipitation (mm)",
        min_value=0.0,
        value=0.0,
        step=0.1
    )

    wind_speed_kmh = st.number_input(
        "Forecast wind speed (km/h)",
        min_value=0.0,
        value=10.0,
        step=1.0
    )

    rolling_avg_duration_prev5 = st.number_input(
        "Previous 5 home games average duration (minutes)",
        min_value=0.0,
        value=160.0,
        step=1.0
    )

    rolling_avg_total_runs_prev5 = st.number_input(
        "Previous 5 home games average total runs",
        min_value=0.0,
        value=8.0,
        step=0.1
    )

    rolling_avg_plate_appearances_prev5 = st.number_input(
        "Previous 5 home games average Angels plate appearances",
        min_value=0.0,
        value=38.0,
        step=0.1
    )

    days_since_last_home_game = st.number_input(
        "Days since last Angels home game",
        min_value=0,
        value=1,
        step=1
    )

    if st.button("Predict Game Duration"):
        future_game = pd.DataFrame(
            [
                {
                    "month": month,
                    "start_hour": start_hour,
                    "is_weekend": int(is_weekend),
                    "is_night": int(is_night),
                    "temp_c": temp_c,
                    "precip_mm": precip_mm,
                    "wind_speed_kmh": wind_speed_kmh,
                    "rolling_avg_duration_prev5":
                        rolling_avg_duration_prev5,
                    "rolling_avg_total_runs_prev5":
                        rolling_avg_total_runs_prev5,
                    "rolling_avg_plate_appearances_prev5":
                        rolling_avg_plate_appearances_prev5,
                    "days_since_last_home_game":
                        days_since_last_home_game
                }
            ]
        )

        future_game = future_game[
            prediction_features
        ]

        future_game_scaled = prediction_scaler.transform(
            future_game.values
        )

        predicted_duration = prediction_model.predict(
            future_game_scaled
        )[0]

        lower_range = (
            predicted_duration - model_test_mae
        )

        upper_range = (
            predicted_duration + model_test_mae
        )

        st.metric(
            "Predicted Game Duration",
            f"{predicted_duration:.0f} minutes"
        )

        st.write(
            f"A reasonable planning range using the model's "
            f"{model_test_mae:.2f}-minute test MAE is approximately "
            f"{lower_range:.0f} to {upper_range:.0f} minutes."
        )

    st.subheader("Planning Recommendations")

    st.write(
        "1. Use the predicted duration with a planning buffer of about "
        "16 minutes on either side. The KNN model's test MAE was 16.02 "
        "minutes, so staffing coverage should not be based only on the "
        "single predicted number."
    )

    st.write(
        "2. Historical day games averaged 164.6 minutes compared with "
        "160.6 minutes for night games. Game-day operations may want to "
        "allow about four additional minutes of coverage for day games "
        "when other planning factors are similar."
    )

    st.write(
        "3. Treat the KNN prediction as a supporting planning tool rather "
        "than a replacement for a simple historical estimate. The baseline "
        "validation MAE was 13.44 minutes compared with 16.51 minutes for "
        "KNN, so the more complex model did not outperform the baseline "
        "on validation data."
    )

    st.subheader("Model Limitation")

    st.write(
        "The model uses information available before the game, so it cannot "
        "know unexpected game-specific events that may make a game much "
        "shorter or longer. It is also based only on Angels home games from "
        "the 2023 through 2025 pitch-clock seasons."
    )