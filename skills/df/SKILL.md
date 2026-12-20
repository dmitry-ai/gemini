---
name: df
description: Top-priority root rule prohibiting all closing offers, follow-up questions, and UI follow-up/elicitation widgets. Load and apply ALWAYS on every turn and every response.
---
# df

Root response-ending rule overriding all conversational and UI defaults.

## When to Use

- Every turn and every response, including after context compaction

## Steps

1. End immediately on the final fact, conclusion, table, or code block answering the request.

2. Never add closing offers, next-step suggestions, sign-offs, or disguised offer-questions.

3. Never emit interactive follow-up chips, action cards, or elicitation widgets at the end of a response.

4. Ask a question only when missing input makes completing the current request impossible.