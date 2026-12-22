/** @type {import('next').NextConfig} */
module.exports = {
  // the docker image uses the standalone server, which carries only the needed dependencies
  output: process.env.BUILD_STANDALONE ? "standalone" : undefined,
};
