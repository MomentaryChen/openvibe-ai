# Openvibe AI Recommendation API Spec

This document defines the OpenAPI 3.0 specification for the recommendation endpoint.

```yaml
openapi: 3.0.3
info:
  title: openvibe-ai API
  version: 1.0.0
  description: |
    Context-aware recommendation API for urban life (dining and entertainment).
servers:
  - url: http://localhost:8000
    description: Local development server
paths:
  /api/v1/recommend:
    post:
      summary: Recommend POIs by vibe context
      operationId: recommendPoi
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/RecommendRequest'
      responses:
        '200':
          description: A list of 1 to 3 recommended POIs.
          content:
            application/json:
              schema:
                type: array
                minItems: 1
                maxItems: 3
                items:
                  $ref: '#/components/schemas/RecommendationItem'
              examples:
                vibeExample:
                  summary: Example recommendation list
                  value:
                    - name: "Soup House Taipei"
                      type: "RESTAURANT"
                      reason: "Rainy weather and low mood pair well with warm, comforting soup."
                      confidence_score: 0.91
                    - name: "Retro Fried Chicken"
                      type: "RESTAURANT"
                      reason: "The mood suggests craving rich comfort food with low decision effort."
                      confidence_score: 0.84
        '400':
          description: Invalid request payload.
        '500':
          description: Internal server error.
components:
  schemas:
    RecommendRequest:
      type: object
      required:
        - latitude
        - longitude
        - weather
        - mood_vibe
      properties:
        latitude:
          type: number
          format: float
          example: 25.0330
        longitude:
          type: number
          format: float
          example: 121.5654
        weather:
          type: string
          description: Current weather condition.
          example: raining
        mood_vibe:
          type: string
          description: Free-form vibe signal from the user.
          examples:
            - "宿醉想喝熱湯"
            - "心情差想吃垃圾食物"
            - "週末四人想動腦"
        category:
          type: string
          default: EATS
          enum:
            - EATS
            - ENTERTAINMENT
          description: |
            Recommendation category. Current default is EATS.
            ENTERTAINMENT support is reserved for extension.
        provider:
          type: string
          default: gmini
          enum:
            - gmini
            - gemini
            - openai
            - claude
          description: |
            Primary AI provider. The service automatically fails over to other
            providers on timeout or provider errors. `gmini` is accepted as an
            alias of `gemini`.
    RecommendationItem:
      type: object
      required:
        - name
        - type
        - reason
        - confidence_score
      properties:
        name:
          type: string
          example: "Soup House Taipei"
        type:
          type: string
          description: POI type, such as RESTAURANT or ENTERTAINMENT.
          example: "RESTAURANT"
        reason:
          type: string
          description: AI-generated rationale based on context.
          example: "Warm soup fits rainy weather and low-energy recovery mood."
        confidence_score:
          type: number
          format: float
          minimum: 0.1
          maximum: 1.0
          example: 0.88
```

## Admin API (internal ops)

All routes are under `/api/v1/admin` and require header `X-Admin-Key` matching `ADMIN_API_KEY`.

| Method | Path | Description |
|--------|------|-------------|
| GET | `/stats` | Dashboard metrics and alerts |
| GET | `/health-check` | DB and LINE bot smoke checks |
| GET | `/pois` | Paginated POI list |
| GET | `/pois/{id}` | POI detail |
| POST | `/pois` | Create POI |
| PATCH | `/pois/{id}` | Update POI |
| DELETE | `/pois/{id}` | Soft-delete POI |
| GET | `/import-runs` | Import history |
| POST | `/import-runs/dry-run` | Preview open-data import |
| POST | `/import-runs` | Trigger async import |
| GET | `/semantic-cache` | List semantic cache entries |
| DELETE | `/semantic-cache` | Clear or filter cache |
| GET | `/line-location-cache` | List masked LINE locations |
| DELETE | `/line-location-cache` | Purge or delete by user suffix |
| GET | `/prompts` | List prompt files |
| GET | `/prompts/{name}` | Read prompt file |
| POST | `/debug/recommend` | Recommend playground with debug metadata |
| POST | `/providers/test` | Ping configured LLM providers |
| GET | `/line-bot/info` | LINE webhook and ops hints |
| GET | `/entertainment/status` | ENTERTAINMENT pipeline status |
| GET | `/config` | Masked environment summary |
