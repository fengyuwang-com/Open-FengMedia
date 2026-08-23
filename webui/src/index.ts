import { createServer } from './server';

const PORT = parseInt(process.env.PORT || '23457', 10);
createServer(PORT);
