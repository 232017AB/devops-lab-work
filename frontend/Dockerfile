# Angular development server (Lab 13, Section 5)
FROM node:24-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
EXPOSE 4200
# 0.0.0.0 makes the dev server reachable outside the container
CMD ["npm", "start", "--", "--host", "0.0.0.0"]
