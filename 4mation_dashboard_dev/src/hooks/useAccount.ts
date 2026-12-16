import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchProfile, type UserProfile } from "../lib/accountApi";
import { useLab211Auth } from "./useLab211Auth";

export const PROFILE_QUERY_KEY = ["profile"];

export function useAccount() {
  const { authenticated, user, loading: authLoading } = useLab211Auth();
  const queryClient = useQueryClient();

  const query = useQuery<UserProfile>({
    queryKey: PROFILE_QUERY_KEY,
    queryFn: fetchProfile,
    enabled: authenticated,
    staleTime: 30_000,
    retry: false,
  });

  const invalidate = () => queryClient.invalidateQueries({ queryKey: PROFILE_QUERY_KEY });

  // Hors connexion, on ne montre jamais un profil resté en cache.
  const profile = authenticated ? (query.data ?? null) : null;

  return {
    authenticated,
    authLoading,
    /** Utilisateur de la session SSO (disponible avant le chargement du profil). */
    user: authenticated ? user : null,
    profile,
    /** Compte administrateur : voit les pages de développement. */
    isAdmin: Boolean(profile?.is_admin),
    loading: authLoading || (authenticated && query.isLoading),
    error: query.error,
    refresh: invalidate,
  };
}
