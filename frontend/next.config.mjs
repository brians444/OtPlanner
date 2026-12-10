/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  turbopack: { root: import.meta.dirname },
  // El bundle offline (scripts/build-bundle.bat) compila con NEXT_OUTPUT=standalone:
  // genera .next/standalone/server.js, que corre con node.exe portable sin npm.
  ...(process.env.NEXT_OUTPUT === "standalone" && {
    output: "standalone",
    outputFileTracingRoot: import.meta.dirname,
  }),
};

export default nextConfig;
