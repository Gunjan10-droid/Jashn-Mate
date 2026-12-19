# Dashboard architecture

The dashboard route layout is a Server Component. Its client shell reads the existing browser session, renders the active navigation, and sets up the dashboard query cache. The dashboard page can still render its static quick actions and workflow on the server. The interactive overview owns the data panels and the personalized welcome.

`useDashboard` reads the account aggregate through `dashboard.service.js`. The service validates [the response contract](api-contract.md), orders events and activity, and derives the outstanding gift count. The shared API client handles cancellation, timeouts, JSON parsing, and error classification. TanStack Query keeps a one-minute freshness window within the signed-in dashboard shell. Switching sessions resets the cache. The event-account flow uses an existing Cognito public app client with authorization code and PKCE. The API Gateway checks access tokens, and account storage is scoped by the verified subject claim. Demo authentication remains available for the existing browser-local features.

The development fixture is an explicit demo source with a visible sample-data notice. A connected account uses the Events API and receives no fixture counts or browser-local activity. The dated festival catalog provides the countdown when the service does not supply an upcoming verified date.

## Winter Elegance

Dashboard styles are scoped in `frontend/src/app/dashboard/winter.css`. Warm ivory `#FAF8F4` and warm borders make up the workspace. Midnight navy `#111827` anchors navigation. Slate `#1E293B` frames the winter welcome, with champagne gold `#D4A853` for active controls and pine green `#256D57` for progress and planning state. The shell uses the existing Geist font.

Layout components share the desktop and mobile navigation definitions. Cards, buttons, badges, skeletons, dialogs, and state messages live under `components/ui`. Native modal dialogs handle keyboard focus, backdrop, and Escape. The CSS winter scene remains decorative and still. Entrance transitions and counters are brief and respect reduced motion.

My Events, Event Planning, and Festival Celebrations are actionable. Calendar, Gift Management, Navigation, Reminders, and AI/Santa Assistant show their availability in navigation and shortcuts.
