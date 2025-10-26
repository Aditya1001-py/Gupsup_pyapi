class Permissions:
    AUTHENTICATED = "AUTHENTICATED"
    ADMIN_ACCESS = "ADMIN_ACCESS"
    

    class Users:
        Read = "users.read"
        Create = "users.create"
        Modify = "user.modify"
        Delete = "user.delete"

    class ApiKeys:
        Read = "apikeys.read"
        Create = "apikeys.create"
        Modify = "apikeys.modify"
        Delete = "apikeys.delete"

    class AuthClaims:
        Read = "authclaims.read"
        Create = "authclaims.create"
        Modify = "authclaims.modify"
        Delete = "authclaims.delete"

    class Instances:
        Read = "instances.read"
        Create = "instances.create"
        Modify = "instances.modify"
        Delete = "instances.delete"
