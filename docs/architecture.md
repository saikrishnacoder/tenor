# Tenor architecture

These views describe the planned application. The current backend exposes a health endpoint and defines the initial user, project, membership, and stakeholder models. Section 8.1 of the Build Guide governs migration columns. The ER view highlights relationships and selected fields.

## Business view

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    Client["Client"] -->|"Describes needs and requests changes"| Workspace["Tenor workspace"]
    Team["Project team"] -->|"Clarifies requirements and checks change effects"| Workspace
    Approver["Project approver"] -->|"Approves plans and changes"| Workspace
    Workspace -->|"Asks for suggestions"| Assistant["External assistant"]
    Assistant -->|"Returns possible improvements"| Workspace
    Workspace -->|"Shows the agreed plan and its history"| Client
```

The client describes what they need, and the project team turns those needs into a plan they can review together. An external assistant can suggest gaps or improvements. An authorized person approves the plan and later changes.

## Technical view

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    SPA["React SPA"] -->|"HTTPS with JSON and a bearer token"| API["FastAPI application"]
    API -->|"PostgreSQL wire protocol over TCP"| DB[("PostgreSQL 16")]
    API -->|"HTTPS with JSON via ai/client.py"| LLM["External LLM provider"]
```

People use Tenor through the React app in their browser. FastAPI checks who is making each request and what they can do in that project. Only the API connects to PostgreSQL, and only its AI client calls the model provider.

## Engineering view

```mermaid
%%{init: {"theme": "neutral"}}%%
flowchart LR
    subgraph API["FastAPI application"]
        Routes["Routers"] -->|"Call for project actions"| Services["Services"]
        Routes -->|"Call for suggestions"| Runner["AI runner"]
        Services -->|"Use"| Models["Models"]
        Runner -->|"Use"| Models
        Runner -->|"Call"| Client["ai/client.py"]
    end

    subgraph DB["PostgreSQL 16"]
        Core[("Core tables")]
        Suggestions[("ai_suggestions")]
        Executions[("ai_executions")]
        Triggers["Append-only triggers"] -->|"Reject updates and deletes on protected tables"| Core
    end

    Services -->|"Read and write under business rules"| Core
    Services -->|"Read and record human review"| Suggestions
    Runner -->|"Store suggestions with provenance"| Suggestions
    Runner -->|"Record AI executions"| Executions
    Client -->|"Calls"| Provider["External LLM provider"]
```

Routers check project membership and roles, then dispatch requests. Services enforce project rules, while the AI runner logs its work and stores suggestions for review. Accepted suggestions become project records through a service after human approval.

## Approving a baseline

```mermaid
%%{init: {"theme": "neutral"}}%%
sequenceDiagram
    actor Person as Approver
    participant SPA as React SPA
    participant Router as FastAPI router
    participant Service as Baseline service
    participant DB as PostgreSQL

    Person->>SPA: Approve the baseline
    SPA->>Router: Submit approval for the project
    Router->>Router: Verify identity and project approval rights
    Router->>Service: Request baseline approval
    Service->>DB: BEGIN
    Service->>DB: Read project requirement versions and approval blockers
    alt Approval is blocked
        Service->>DB: ROLLBACK
        Service-->>Router: Return blocking reasons
        Router-->>SPA: Show what must be resolved
    else Approval can proceed
        Service->>Service: Compute the hash of the selected versions in a fixed order
        Service->>DB: Insert the baseline and its version links and approval record
        Note over DB: Triggers reject UPDATE and DELETE on requirement_versions and baselines and baseline_requirements
        alt Database rejects a write
            DB-->>Service: Report the write error
            Service->>DB: ROLLBACK
            Service-->>Router: Return approval failure
            Router-->>SPA: Report that approval could not be saved
        else All writes succeed
            Service->>DB: COMMIT
            alt Commit succeeds
                DB-->>Service: Confirm commit
                Service-->>Router: Return the saved baseline
                Router-->>SPA: Show the baseline number and hash
            else Database rejects the commit
                DB-->>Service: Report that the transaction was aborted
                Service-->>Router: Return approval failure
                Router-->>SPA: Report that approval could not be saved
            end
        end
    end
```

A baseline records exactly which requirement versions were approved. The baseline, its requirement links, and the approval record are saved in one transaction. PostgreSQL triggers reject edits and deletes on the protected history tables.

## Change request to new baseline

```mermaid
%%{init: {"theme": "neutral"}}%%
sequenceDiagram
    actor Builder as Project team member
    actor Approver as Project approver
    participant SPA as React SPA
    participant Router as FastAPI router
    participant Services as API services
    participant Runner as AI runner
    participant Client as AI client
    participant LLM as External LLM provider
    participant DB as PostgreSQL

    Builder->>SPA: Describe the change and identify affected requirements
    SPA->>Router: Submit change request
    Router->>Router: Verify project membership and role
    Router->>Services: Record the request against its source baseline
    Services->>DB: Save the project change request
    Note over Services,DB: Deterministic impact analysis
    Services->>DB: Read the project trace links
    Services->>Services: Traverse links and record the paths to affected items
    Services->>DB: Save graph impacts and flag affected links for review
    Services-->>Router: Return graph impacts
    opt AI suggestions requested
        Note over Runner,LLM: AI suggestions only
        Router->>Runner: Request possible additional impacts
        Runner->>Client: Pass scrubbed project summaries
        Client->>LLM: Request possible impacts
        LLM-->>Client: Return possible impacts
        Client-->>Runner: Return response
        Runner->>Runner: Validate response and provenance labels
        Runner->>DB: Log the run and save valid results as suggestions
        Runner-->>Router: Return staged suggestions
    end
    Router-->>SPA: Show graph impacts and AI suggestions in separate lists
    Approver->>SPA: Review suggestions and submit the edited change for approval
    SPA->>Router: Submit the human decisions and approval
    Router->>Router: Verify project approval rights
    Router->>Services: Apply the approved change
    Services->>DB: BEGIN
    Services->>DB: Recheck the source baseline and approval blockers
    alt Approval is blocked
        Services->>DB: ROLLBACK
        Services-->>Router: Return the reason approval did not complete
        Router-->>SPA: Show what must be resolved
    else Approval can proceed
        Note over Services,DB: Human-authorized writes and deterministic baseline calculation
        Services->>DB: Record human decisions and insert new requirement versions
        Services->>Services: Compute the new baseline hash and diff
        Services->>DB: Insert the next baseline and its version links and approval record
        Services->>DB: Mark the change approved
        alt All writes succeed
            Services->>DB: COMMIT
            alt Commit succeeds
                DB-->>Services: Confirm commit
                Services-->>Router: Return the saved baseline and diff
                Router-->>SPA: Show the next baseline and changes
            else Database rejects the commit
                DB-->>Services: Report that the transaction was aborted
                Services-->>Router: Return approval failure
                Router-->>SPA: Report that the change could not be approved
            end
        else Database rejects a write
            DB-->>Services: Report the write error
            Services->>DB: ROLLBACK
            Services-->>Router: Return approval failure
            Router-->>SPA: Report that the change could not be approved
        end
    end
```

Tenor follows the links already recorded in the project to find affected items. AI can suggest additional effects for human review. Approval creates new requirement versions and a new baseline while preserving the earlier baseline.

## Data model

```mermaid
%%{init: {"theme": "neutral"}}%%
erDiagram
    USERS ||..o{ PROJECTS : owns
    USERS ||--o{ PROJECT_MEMBERS : has
    PROJECTS ||--o{ PROJECT_MEMBERS : has
    PROJECTS ||..o{ STAKEHOLDERS : has
    PROJECTS ||..o{ REQUIREMENTS : owns
    REQUIREMENTS ||..o{ REQUIREMENT_VERSIONS : has
    REQUIREMENT_VERSIONS ||..o{ ACCEPTANCE_CRITERIA : has
    REQUIREMENT_VERSIONS ||..o{ AUDIT_FINDINGS : has
    PROJECTS ||..o{ BASELINES : has
    BASELINES ||--o{ BASELINE_REQUIREMENTS : contains
    REQUIREMENT_VERSIONS ||--o{ BASELINE_REQUIREMENTS : appears_in
    BASELINES ||..o{ APPROVALS : has
    STAKEHOLDERS ||..o{ APPROVALS : gives
    PROJECTS ||..o{ COMPONENTS : has
    COMPONENTS ||..o{ INTERFACES : is_source_for
    COMPONENTS ||..o{ INTERFACES : is_target_for
    PROJECTS ||..o{ DIAGRAMS : has
    PROJECTS ||..o{ ADRS : has
    PROJECTS ||..o{ TEST_CASES : has
    PROJECTS ||..o{ TRACE_LINKS : has
    PROJECTS ||..o{ CHANGE_REQUESTS : has
    BASELINES ||..o{ CHANGE_REQUESTS : is_source_for
    CHANGE_REQUESTS ||..o{ CHANGE_IMPACTS : has
    PROJECTS ||..o{ ESTIMATE_SCENARIOS : has
    CHANGE_REQUESTS |o..o{ ESTIMATE_SCENARIOS : informs
    PROJECTS ||..o{ RISKS : has
    PROJECTS ||..o{ AI_EXECUTIONS : logs
    AI_EXECUTIONS ||..o{ AI_SUGGESTIONS : produces

    REQUIREMENT_VERSIONS {
        uuid id PK
        uuid requirement_id FK
        int version
        string provenance
        string validation_status
        int quality_score
    }
    BASELINES {
        uuid id PK
        uuid project_id FK
        int number
        string hash
    }
    BASELINE_REQUIREMENTS {
        uuid baseline_id FK
        uuid requirement_version_id FK
    }
    TRACE_LINKS {
        uuid project_id FK
        string source_type
        uuid source_id
        string target_type
        uuid target_id
    }
    AI_SUGGESTIONS {
        uuid id PK
        uuid execution_id FK
        string provenance
        string status
    }
```

A project groups members, requirements, designs, tests, and changes. The baseline points to the precise requirement versions that were approved. AI suggestions are linked to the executions that produced them.

## Assumptions

- An approver may be a client or a member of the project team.
- The container view assumes TCP for PostgreSQL and HTTPS with JSON for the model provider.
- Change approval rechecks the source baseline and saves all approval writes in one transaction.
- Estimates may belong to a project without belonging to a change request.
