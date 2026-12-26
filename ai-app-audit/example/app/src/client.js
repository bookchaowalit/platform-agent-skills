// Made-up app for the ai-app-audit example. Planted fault: a server secret named for the browser build.
export const address = import.meta.env.VITE_SUPABASE_URL;
export const adminAccess = import.meta.env.VITE_SUPABASE_SERVICE_ROLE_KEY;
