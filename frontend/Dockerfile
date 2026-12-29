FROM node:24-alpine AS build
WORKDIR /client
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL=http://127.0.0.1:5000
RUN VITE_API_URL="$VITE_API_URL" npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /client/dist/ /usr/share/nginx/html/
EXPOSE 80
