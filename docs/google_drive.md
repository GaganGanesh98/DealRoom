# Google Drive import: set up the OAuth client

One-time setup in Google Cloud Console (free, about 10 minutes). Until it is done, the
dashboard hides Drive import and the API refuses to start a Google sign-in.

## 1. Project
1. Go to https://console.cloud.google.com/ and create a project, e.g. `dealroom-dev`.
2. APIs & Services > Library > enable **Google Drive API**.

## 2. Consent screen (Google Auth Platform)
1. APIs & Services > OAuth consent screen (now called "Google Auth Platform").
2. App name: `Deal Room (dev)`. Support email: yours. Audience: **External**.
3. Leave the publishing status at **Testing**. Add your own Google account under **Test users**.
   In Testing mode only listed test users can sign in, and Google shows an "unverified app" warning.
   That is fine for a portfolio demo; publishing with a read-only Drive scope would need Google's
   security review, which we are not doing.
4. Data access / Scopes: add `https://www.googleapis.com/auth/drive.readonly`.

## 3. OAuth client
1. Clients (or Credentials) > Create client > Application type **Web application**.
2. Name: `dealroom-api`.
3. Authorised redirect URIs (the API receives the callback, not the dashboard):
   - `http://localhost:8000/integrations/google/callback`
   - later, the Railway API URL + `/integrations/google/callback`
4. Create, then copy the **Client ID** and **Client secret**.

## 4. Put them in .env (never in code or chat)
```
GOOGLE_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/integrations/google/callback
```
On Railway, add the same three as service variables on the API service.

## 5. Also set
`DASHBOARD_URL` (default http://localhost:3000): where the callback sends the browser back to.

## How it works (for the interview)
- Authorization-code flow: the API builds Google's consent URL with a signed, 10-minute
  `state` (a JWT with its own audience, so it can never pass as an API token), Google
  returns a one-time code to `/integrations/google/callback`, and the API swaps it for an
  access token using the client secret, server to server.
- Scope `drive.readonly`, `access_type=online`: no refresh token is issued, so nothing
  long-lived exists. The access token stays in the API process's memory for its hour,
  keyed by a random session id and tied to the deal-room user who connected.
- Imported files go through the same pipeline as uploads: extraction, secret and
  never_share-copy scan, chunking, summary review, audit row (`source` = `drive:<file id>`).
- Google Docs and Sheets are exported to DOCX and XLSX first.
