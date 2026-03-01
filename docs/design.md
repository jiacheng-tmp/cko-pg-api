# Requirements

## Assumptions

1. Payment gateway would support multiple payment approaches, for the time being we will be using cards
2. 

## Functional requirements

1. Process (forward) payment with validations
2. Retrieve a previous payment

## Non functional requirements

- Low latency (but should be acceptable with sub-second level, TODO)
- Concurrency
- Scalability - deploying the service as business grows. 

# Designs

## Metadata

### Endpoints
```
  @app.post("/payments") → ProcessPaymentRequest PaymentResponse                                                                                                                                                                                                            
  @app.get("/payments/{payment_id}") → PaymentResponse     
```

### Data Models
See original requirement docs

### Design components

|payment-service|processor|cache|DB(not needed)|client|
observability
Draw a graph
