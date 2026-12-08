import type { NextConfig } from "next";

const config: NextConfig = {
  output: "standalone", // small image for Railway
  // Uploads go through a server action (the token is in an httpOnly cookie). The default
  // limit is 1 MB; the API accepts files up to 20 MB, plus room for the form fields.
  experimental: { serverActions: { bodySizeLimit: "21mb" } },
};

export default config;
