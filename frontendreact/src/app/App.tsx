import { RouterProvider } from 'react-router';
import { router } from './routes';
import { Toaster } from 'sonner';
import { LanguageProvider } from './contexts/LanguageContext';

export default function App() {
  return (
    <LanguageProvider>
      <Toaster position="top-center" richColors />
      <RouterProvider router={router} />
    </LanguageProvider>
  );
}
