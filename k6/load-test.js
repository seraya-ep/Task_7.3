import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '20s', target: 5 },
    { duration: '40s', target: 15 },
    { duration: '20s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.05'],
    http_req_duration: ['p(95)<800'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://app-service:8000';

export default function () {
  const id = `${__VU}-${__ITER}-${Date.now()}`;
  const user = {
    email: `user-${id}@example.com`,
    phone: `+12345678${__VU}`,
    password: 'securepassword',
    first_name: 'John',
    last_name: 'Doe',
  };

  const reg = http.post(`${BASE_URL}/register`, JSON.stringify(user), {
    headers: { 'Content-Type': 'application/json' },
  });
  check(reg, { 'register is 200': (r) => r.status === 200 });

  const auth = http.post(`${BASE_URL}/auth`, JSON.stringify({ email: user.email, password: user.password }), {
    headers: { 'Content-Type': 'application/json' },
  });
  check(auth, { 'auth is 200': (r) => r.status === 200, 'token exists': (r) => !!r.json('token') });

  const token = auth.json('token');
  const profile = http.get(`${BASE_URL}/user/profile`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  check(profile, { 'profile is 200': (r) => r.status === 200, 'first_name is John': (r) => r.json('first_name') === 'John' });

  sleep(1);
}
