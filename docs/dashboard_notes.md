# Dashboard Notes
## Who the dashboard is for and what decision it helps with
The dashboard is designed for a Los Angeles Angels gameday operations manager. It helps the manager decide how much time to plan for staffing and other gameday operations coverage for an upcoming home game at Angel Stadium.

## The question each page answers
**Page 1 – What Happened:** 
What does the history show about Angels homegame duration?

**Page 2 – How Good Are the Predictions:** 
How accurate are the game duration predictions, and where does the model miss?

**Page 3 – What Should We Do:** 
How much time should gameday operations plan for an upcoming Angels home game?

## AI Feature
**Prompt:** 
Write 2–3 plain sentences for an Angels gameday operations manager that state the predicted duration, actual duration, and prediction miss, then briefly describe relevant context from the supplied game facts. Use only the supplied facts and do not add unsupported causes, records, or conclusions or claim that weather or recent game history caused the duration.

**Summary 1 – ANA202504040:** 
Predicted 151.6 minutes and actual 194 minutes, a 42.4-minute underprediction. The summary correctly identified it as a night game against Cleveland and noted the 187-day gap since the previous Angels home game.

**Summary 2 – ANA202507070:** 
Predicted 147.0 minutes and actual 174 minutes, a 27.0-minute underprediction. The summary correctly described the night game against Texas and the recent 174-minute five-game average.

**Summary 3 – ANA202509280:** 
Predicted 156.4 minutes and actual 163 minutes, a 6.6-minute underprediction. The summary correctly described the day game against Houston and the supplied weather and recent-game information.

**Review findings:** 
All three checked summaries correctly reported the predicted and actual durations and the size and direction of the prediction miss. None added an unsupported explanation for why the game lasted as long as it did.

**Estimated API cost:** 
The final pipeline generated all 81 test game summaries in 9 API requests at an estimated cost of **$0.0043**.

## One thing you'd add with more time
I would add additional post pitch clock seasons as they become available and retrain the model with more historical games to see whether prediction accuracy improves.