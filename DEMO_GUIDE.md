# Five-minute demonstration

| Time | Show |
| --- | --- |
| 0:00–0:45 | Open the gallery. Filter to Tech, view a product and add it to the bag. Register a fictional customer. |
| 0:45–1:35 | Add a fictional address and reserve the order. Simulate a timeout, then approve a new attempt on the same order. Show the order activity and checkout total. |
| 1:35–2:40 | Sign into Operations using the local admin you created. Open the order and move it to processing and then shipped. Return to the customer's account and show the tracking number and estimated delivery. Use two browser profiles to keep both roles signed in. |
| 2:40–3:30 | Open Inventory. Adjust stock for a product and show its inventory history. Open the dashboard and show simulated revenue, order counts, and stock alerts. |
| 3:30–4:20 | Show System health and the API docs. Explain how a PostgreSQL transaction produces an outbox record and how the worker handles duplicate delivery. |
| 4:20–5:00 | Show the 100-request contention result, the coverage report and the scope of the performance measurements. Explain the failure and double-payment scenarios tested. |

Run the seed with `--history` for the fictional dashboard activity and create a local administrator before the demo. Start the full Compose stack with the monitoring profile if Grafana is part of the walkthrough. The native runner is sufficient for the storefront and administration flow.
