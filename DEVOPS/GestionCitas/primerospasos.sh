# ==============================================================================
# 1. Creación del Namespace de PRE
# ==============================================================================
oc new-project p1042-pre --display-name="HSP - Portal de Cites - PRE"
oc project p1042-pre

# ==============================================================================
# 2. Delegación de Permisos a la ServiceAccount de Jenkins
# ==============================================================================
# Asignar rol 'edit' a la cuenta de servicio que usa Jenkins en el clúster
oc policy add-role-to-user edit system:serviceaccount:p1042:jenkins -n p1042-pre 2>/dev/null || \
oc policy add-role-to-user edit system:serviceaccount:p1042:default -n p1042-pre

# ==============================================================================
# 3. Aplicación Manual de RBAC Hazelcast (Excluido de Jenkins por Directriz 2)
# ==============================================================================
cd ~/Litocruz/DEVOPS/GestionCitas/selfmng-mdw
oc apply -f openshift/pre/rbac-hazelcast.yaml -n p1042-pre

# ==============================================================================
# 4. Inyección de Secretos y ConfigMap
# ==============================================================================
oc apply -f openshift/pre/secret-db.yaml -n p1042-pre
oc apply -f openshift/pre/secret-tokenizer.yaml -n p1042-pre
oc apply -f openshift/pre/configmap.yaml -n p1042-pre

# ==============================================================================
# 5. Despliegue del Service Interno (ClusterIP - Restricción Perimetral)
# ==============================================================================
oc apply -f openshift/pre/service.yaml -n p1042-pre

# ==============================================================================
# 6. Auditoría de Estado
# ==============================================================================
oc get rolebindings,secrets,configmaps,svc -n p1042-pre
