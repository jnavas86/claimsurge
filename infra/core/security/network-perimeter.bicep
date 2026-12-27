metadata description = 'A network security perimeter around Cosmos DB, for subscriptions whose policy switches public access off. Only managed identities of this subscription, and listed addresses, get in. Preview for Cosmos DB.'
param name string
param location string = resourceGroup().location
param tags object = {}

@description('The Cosmos DB account to put inside the perimeter.')
param accountName string

@description('Public IP address of your own computer, or empty. A person\'s sign-in is not a managed identity, so their computer is let in by address.')
param allowedClientIp string = ''

resource account 'Microsoft.DocumentDB/databaseAccounts@2026-03-15' existing = {
  name: accountName
}

resource perimeter 'Microsoft.Network/networkSecurityPerimeters@2026-03-01' = {
  name: name
  location: location
  tags: tags
  properties: {}
}

resource profile 'Microsoft.Network/networkSecurityPerimeters/profiles@2026-03-01' = {
  parent: perimeter
  name: 'database'
  properties: {}
}

// Such as the web app's identity. The Cosmos DB data roles still decide who can read or write.
resource ownSubscription 'Microsoft.Network/networkSecurityPerimeters/profiles/accessRules@2026-03-01' = {
  parent: profile
  name: 'own-subscription'
  properties: { direction: 'Inbound', subscriptions: [{ id: subscription().id }] }
}

resource developerComputer 'Microsoft.Network/networkSecurityPerimeters/profiles/accessRules@2026-03-01' = if (!empty(allowedClientIp)) {
  parent: profile
  name: 'developer-computer'
  properties: { direction: 'Inbound', addressPrefixes: ['${allowedClientIp}/32'] }
}

// Enforced: only these rules decide who reaches the database.
resource association 'Microsoft.Network/networkSecurityPerimeters/resourceAssociations@2026-03-01' = {
  parent: perimeter
  name: 'cosmos'
  properties: {
    accessMode: 'Enforced'
    privateLinkResource: { id: account.id }
    profile: { id: profile.id }
  }
  dependsOn: [ownSubscription, developerComputer]
}
