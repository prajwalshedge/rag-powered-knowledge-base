/** @type {import('next').NextConfig} */
const nextConfig = {
  // Produces a self-contained server bundle used by the Docker runtime stage
  output: "standalone",

  async rewrites() {
    // In Docker, NEXT_PUBLIC_API_URL points directly to the backend container.
    // This rewrite is only used during local `npm run dev`.
    return [
      {
        source: "/api/:path*",
        destination: "http://localhost:8000/api/:path*",
      },
    ];
  },
};

module.exports = nextConfig;
