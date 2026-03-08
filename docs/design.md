# Design assumptions

1. The creation and confirm of payment are in the same API call, no complex mechanisms like 2FA / other interactions

2. OK to see CVV by payment gateway

3. The payment type is CARD only. We may want to explore it to future types, and schmas needs to be updated with different transaction types in details. 