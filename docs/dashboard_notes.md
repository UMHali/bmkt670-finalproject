# Dashboard Notes
## User and Decision
The dashboard is designed for a Los Angeles Angels game-day operations manager. It helps the manager decide how long to plan staffing and other game-day operations coverage for an upcoming home game at Angel Stadium.

## Dashboard Pages
**Page 1 – What Happened:** What does the history show about Angels home-game duration?  
Shows game duration over time and average duration for day versus night games, with a season filter.

**Page 2 – How Good Are the Predictions:** How accurate are the game-duration predictions, and where does the model miss?  
Compares predicted and actual duration for validation and test games. The baseline validation MAE is 13.44 minutes, KNN validation MAE is 16.51 minutes, and KNN test MAE is 16.02 minutes. It also shows the largest misses and flags misses greater than twice the model MAE as unusual.

**Page 3 – What Should We Do:** How much time should game-day operations plan for an upcoming Angels home game?  
Provides planning recommendations and an interactive tool that uses the saved KNN model to predict an upcoming game duration and displays a planning range of the prediction plus or minus the 16.02-minute test MAE.

## AI Feature
**Prompt:** Write 2–3 plain sentences for an Angels game-day operations manager that state the predicted duration, actual duration, and prediction miss, then briefly describe relevant context from the supplied game facts. Use only the supplied facts and do not add unsupported causes, records, or conclusions or claim that weather or recent game history caused the duration.

**Checked summary 1 – ANA202504040:**  
“The game against CLE on April 4, 2025, was scheduled for 6:38 p.m. at night, with a temperature of 18.3°C, no precipitation, and wind at 22.3 km/h. The predicted duration was 151.6 minutes, compared with an actual duration of 194 minutes. The previous five-game averages were 168.6 minutes, 8.8 total runs, and 40.2 Angels plate appearances; it had been 187 days since the Angels’ last home game.”

**Checked summaries 2 and 3:** Add after the full AI run is completed.

**Review findings:** The first checked summary matched the supplied game facts and did not invent a cause or unsupported information. The prompt was then revised to emphasize the prediction miss and explicitly prevent unsupported causal claims.

**Estimated API cost:** Add the final estimate printed by `ai/generate_summaries.py` after all 81 test summaries are generated.

## With More Time
I would add additional post-pitch-clock seasons as they become available and retrain the model with more historical games to see whether prediction accuracy improves.