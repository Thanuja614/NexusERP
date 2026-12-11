import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Building2, Lock, Shield } from "lucide-react";
import { useAuthStore } from "../../app/authStore";
import { api, ApiError } from "../../services/apiClient";
import type { TokenPair } from "../../types/erp";

const loginSchema = z.object({
  organization_code: z.string().min(2, "Organization code is required"),
  username_or_email: z.string().min(2, "Username or email is required"),
  password: z.string().min(6, "Password must be at least 6 characters"),
});

const registerSchema = z.object({
  code: z.string().min(2).max(32),
  name: z.string().min(2),
  legal_name: z.string().min(2),
  default_currency: z.string().length(3),
  admin_email: z.string().email(),
  admin_username: z.string().min(3),
  admin_full_name: z.string().min(2),
  admin_password: z.string().min(8),
});

type LoginForm = z.infer<typeof loginSchema>;
type RegisterForm = z.infer<typeof registerSchema>;

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const setSession = useAuthStore((s) => s.setSession);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [infoMsg, setInfoMsg] = useState<string | null>(null);

  const loginForm = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
    defaultValues: { organization_code: "MERIDIAN", username_or_email: "", password: "" },
  });

  const regForm = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: {
      code: "",
      name: "",
      legal_name: "",
      default_currency: "USD",
      admin_email: "",
      admin_username: "",
      admin_full_name: "",
      admin_password: "",
    },
  });

  const onLogin = async (values: LoginForm) => {
    setErrorMsg(null);
    try {
      const tokens = await api.post<TokenPair>("/iam/auth/login", values);
      setSession(tokens, values.organization_code.toUpperCase());
      navigate("/");
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Authentication failed.");
    }
  };

  const onRegister = async (values: RegisterForm) => {
    setErrorMsg(null);
    setInfoMsg(null);
    try {
      await api.post("/organizations/register", {
        ...values,
        code: values.code.toUpperCase(),
        default_currency: values.default_currency.toUpperCase(),
      });
      setInfoMsg(`Organization '${values.code.toUpperCase()}' provisioned. You can now sign in.`);
      loginForm.setValue("organization_code", values.code.toUpperCase());
      loginForm.setValue("username_or_email", values.admin_username);
      setMode("login");
    } catch (err) {
      setErrorMsg(err instanceof ApiError ? err.detail : "Registration failed.");
    }
  };

  return (
    <div className="flex min-h-screen bg-slate-100">
      <div className="hidden w-5/12 flex-col justify-between bg-enterprise-900 p-10 text-slate-200 lg:flex">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded bg-enterprise-500 text-sm font-bold text-white">
              NX
            </div>
            <span className="text-xl font-semibold text-white">NexusERP</span>
          </div>
          <h1 className="mt-12 text-3xl font-semibold leading-tight text-white">
            Unified Enterprise Resource Planning & Decision Intelligence
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-slate-300">
            Integrated double-entry accounting, multi-warehouse supply chain, HR &amp; payroll,
            manufacturing MRP, workflow approvals, and local predictive analytics under strict
            multi-tenant isolation.
          </p>
        </div>

        <div className="space-y-3 border-t border-slate-800 pt-6 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-emerald-400" />
            <span>Role-Based Access Control &amp; Immutable Financial Audit Trails</span>
          </div>
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-blue-400" />
            <span>Multi-Company, Multi-Currency &amp; Multi-Branch Consolidation</span>
          </div>
        </div>
      </div>

      <div className="flex flex-1 items-center justify-center p-6">
        <div className="w-full max-w-md rounded-lg border border-slate-200 bg-white p-7 shadow-sm">
          <div className="mb-5 flex border-b border-slate-200">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`flex-1 pb-2.5 text-sm font-medium ${
                mode === "login"
                  ? "border-b-2 border-enterprise-600 text-enterprise-600"
                  : "text-slate-500"
              }`}
            >
              Enterprise Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`flex-1 pb-2.5 text-sm font-medium ${
                mode === "register"
                  ? "border-b-2 border-enterprise-600 text-enterprise-600"
                  : "text-slate-500"
              }`}
            >
              Provision Tenant
            </button>
          </div>

          {errorMsg && (
            <div className="mb-4 rounded border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {errorMsg}
            </div>
          )}
          {infoMsg && (
            <div className="mb-4 rounded border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
              {infoMsg}
            </div>
          )}

          {mode === "login" ? (
            <form onSubmit={loginForm.handleSubmit(onLogin)} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Organization Code
                </label>
                <input
                  {...loginForm.register("organization_code")}
                  placeholder="MERIDIAN"
                  className="erp-input uppercase"
                />
                {loginForm.formState.errors.organization_code && (
                  <p className="mt-1 text-xs text-rose-600">
                    {loginForm.formState.errors.organization_code.message}
                  </p>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">
                  Username or Corporate Email
                </label>
                <input
                  {...loginForm.register("username_or_email")}
                  placeholder="meridian_admin"
                  className="erp-input"
                />
                {loginForm.formState.errors.username_or_email && (
                  <p className="mt-1 text-xs text-rose-600">
                    {loginForm.formState.errors.username_or_email.message}
                  </p>
                )}
              </div>

              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Password</label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-2.5 top-2 h-4 w-4 text-slate-400" />
                  <input
                    type="password"
                    {...loginForm.register("password")}
                    placeholder="••••••••"
                    className="erp-input pl-8"
                  />
                </div>
                {loginForm.formState.errors.password && (
                  <p className="mt-1 text-xs text-rose-600">
                    {loginForm.formState.errors.password.message}
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={loginForm.formState.isSubmitting}
                className="erp-btn-primary w-full py-2"
              >
                {loginForm.formState.isSubmitting ? "Authenticating..." : "Sign In to Workspace"}
              </button>
            </form>
          ) : (
            <form onSubmit={regForm.handleSubmit(onRegister)} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Org Code</label>
                  <input {...regForm.register("code")} placeholder="ACME" className="erp-input uppercase" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Currency</label>
                  <input {...regForm.register("default_currency")} placeholder="USD" className="erp-input uppercase" />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Organization Name</label>
                <input {...regForm.register("name")} placeholder="Acme Global Corp" className="erp-input" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Legal Entity Name</label>
                <input {...regForm.register("legal_name")} placeholder="Acme Global Corporation Inc." className="erp-input" />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Admin Username</label>
                  <input {...regForm.register("admin_username")} placeholder="acme_admin" className="erp-input" />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-700">Full Name</label>
                  <input {...regForm.register("admin_full_name")} placeholder="Jane Doe" className="erp-input" />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Admin Email</label>
                <input {...regForm.register("admin_email")} placeholder="admin@acme.example.com" className="erp-input" />
              </div>
              <div>
                <label className="mb-1 block text-xs font-medium text-slate-700">Admin Password</label>
                <input type="password" {...regForm.register("admin_password")} className="erp-input" />
              </div>
              <button
                type="submit"
                disabled={regForm.formState.isSubmitting}
                className="erp-btn-primary w-full py-2"
              >
                {regForm.formState.isSubmitting ? "Provisioning..." : "Create Tenant Organization"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
};
