# Stage 0, the build stage, compiles the frontend with the same Node
# version the test suite requires.
FROM node:22 AS build-stage

WORKDIR /app

COPY package*.json /app/

RUN npm ci

COPY ./ /app/

ARG VITE_API_URL=${VITE_API_URL}

RUN npm run build


# Stage 1, based on Nginx, serves only the compiled application
FROM nginx:1

# Debian's current security fixes are applied, so the image carries them even
# when the base image has not been rebuilt yet. APT_REFRESH takes part in the
# layer's cache key; CI passes the date, so a cached layer is never more than
# a day behind Debian.
ARG APT_REFRESH=unset
RUN echo "security refresh ${APT_REFRESH}" \
 && sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
 && apt-get update && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

COPY --from=build-stage /app/dist/ /usr/share/nginx/html

COPY ./nginx.conf /etc/nginx/conf.d/default.conf
COPY ./nginx-backend-not-found.conf /etc/nginx/extra-conf.d/backend-not-found.conf
