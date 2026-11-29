---
name: skill_frontend
description: Build and deploy the Café browser frontend to private S3 behind CloudFront.
---
# skill_frontend
1. Inspect current PHP-generated pages and separate presentation from server-side business logic.
2. Implement static frontend assets and API client; do not expose secrets in browser code.
3. Configure API base URL, CORS, error states, and authentication token handling.
4. Upload only generated frontend artifacts to the stack-owned bucket.
5. Verify S3 public access is blocked and CloudFront OAC is the only read path.
6. Test HTTPS, routing, API calls, browser console, and cache behavior.
