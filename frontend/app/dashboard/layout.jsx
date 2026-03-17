import AuthProvider from "@/lib/AuthProvider";
import Sidebar from "@/components/Sidebar";

export default function DashboardLayout({ children }) {
  return (
    <AuthProvider>
      <div className="flex h-screen overflow-hidden bg-gray-50">
        <Sidebar />
        <main className="flex-1 overflow-hidden flex flex-col">
          {children}
        </main>
      </div>
    </AuthProvider>
  );
}
