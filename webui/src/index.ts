import { createServer } from './server';

const PORT = parseInt(process.env.PORT || '23457', 10);
const HOST = process.env.FENGMEDIA_HOST || '127.0.0.1';
createServer(PORT, HOST);
