# Linear Regression vs. Local LLM + RAG

## Experiment setup

The task is to predict the number of cups of lemonade sold in one day from that day's high temperature in degrees Celsius. The synthetic target follows `round(17 + 4.2 × temperature + seeded integer noise)`, using seed 23 and noise from -2 to 2 cups.

Reference temperatures used to fit regression and build the RAG collection: 10, 14, 18, 22, 26, 30, 34 °C.
Held-out test temperatures: 12, 20, 28 °C. Their target values were kept out of both prediction inputs and were used only to calculate errors after prediction.

Linear regression: scikit-learn `LinearRegression`, fitted on 7 reference rows. LLM: local Ollama model `llama3.2:3b`. Embeddings: local Ollama model `nomic-embed-text`.

The RAG index contains only the reference observations. For each held-out input, the query contains its temperature but not its order count. The LLM receives the three highest cosine-similarity reference observations and is asked for a numeric estimate; it does not call or receive the regression model.

## Results

| High temperature (°C) | Actual orders | Regression prediction | Regression absolute error | LLM + RAG prediction | LLM absolute error |
|---:|---:|---:|---:|---:|---:|
| 12 | 65 | 67.61 | 2.61 | 85.00 | 20.00 |
| 20 | 101 | 101.18 | 0.18 | 85.00 | 16.00 |
| 28 | 137 | 134.75 | 2.25 | 83.00 | 54.00 |

Mean absolute error (MAE): regression **1.68 cups**; local LLM + RAG **30.00 cups**.

## Retrieved evidence and model responses

### Test input: 12 °C

- `Reference observation: At a daily high temperature of 10 degrees Celsius, the stand sold 59 cups of lemonade that day.` (cosine similarity 0.883)
- `Reference observation: At a daily high temperature of 14 degrees Celsius, the stand sold 74 cups of lemonade that day.` (cosine similarity 0.882)
- `Reference observation: At a daily high temperature of 22 degrees Celsius, the stand sold 110 cups of lemonade that day.` (cosine similarity 0.877)
- Local model response: `85`

### Test input: 20 °C

- `Reference observation: At a daily high temperature of 22 degrees Celsius, the stand sold 110 cups of lemonade that day.` (cosine similarity 0.889)
- `Reference observation: At a daily high temperature of 14 degrees Celsius, the stand sold 74 cups of lemonade that day.` (cosine similarity 0.880)
- `Reference observation: At a daily high temperature of 30 degrees Celsius, the stand sold 143 cups of lemonade that day.` (cosine similarity 0.879)
- Local model response: `85`

### Test input: 28 °C

- `Reference observation: At a daily high temperature of 26 degrees Celsius, the stand sold 127 cups of lemonade that day.` (cosine similarity 0.900)
- `Reference observation: At a daily high temperature of 22 degrees Celsius, the stand sold 110 cups of lemonade that day.` (cosine similarity 0.898)
- `Reference observation: At a daily high temperature of 14 degrees Celsius, the stand sold 74 cups of lemonade that day.` (cosine similarity 0.897)
- Local model response: `83`

## Discussion and limitations

In this run, regression's MAE was 1.68 cups compared with 30.00 cups for the local LLM + RAG. Regression fits the deliberately linear relationship using all seven labeled reference rows. The LLM only sees three retrieved examples and is not trained or calibrated to interpolate this numerical relationship, so it produced less accurate estimates.

RAG was useful for exposing which reference examples informed each answer, but it did not make these predictions reliable. Cosine similarity over short numeric descriptions can rank semantically similar wording above numerical closeness; some retrieved temperatures are farther from the query than other available reference rows. A supervised model is preferable when the inputs and target are structured numbers and a stable relationship can be learned from labeled data. An LLM is more suitable when interpreting language-rich context is central and exact numerical prediction is not the main task.

This is a small synthetic experiment with one seed, three test cases, one local model, and one reported run. LLM output varied between repeated runs in development. A larger real dataset, more held-out cases, and repeated trials would be needed for stronger conclusions.
